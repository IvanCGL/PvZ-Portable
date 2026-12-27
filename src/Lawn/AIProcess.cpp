#ifdef PVZP_AI_PROCESS

#include "MechanicsObserver.h"
#include "AIProcess.h"
#include "AIAdventure.h"
#include "LawnApp.h"
#include "ProjectVersion.h"
#ifdef PVZP_OBSERVER_TEST
#include "misc/MTRand.h"
#include "Common.h"
#endif

#include <SDL3/SDL.h>
#include <nlohmann/json.hpp>

#include <limits>
#include <cerrno>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <set>
#include <stdexcept>
#include <string_view>
#include <vector>

#include <fcntl.h>
#include <poll.h>
#include <sys/stat.h>
#include <unistd.h>

namespace
{
using Json = nlohmann::json;
namespace fs = std::filesystem;
constexpr size_t MaxRequestBytes = 64 * 1024;

bool Within(const fs::path& path, const fs::path& root)
{
	for (auto current = path;; current = current.parent_path())
	{
		if (fs::equivalent(current, root))
			return true;
		if (current == current.root_path())
			return false;
	}
}

struct SessionPaths
{
	fs::path resources;
	fs::path saves;
};

SessionPaths PrepareSession(int argc, char** argv)
{
	SessionPaths paths;
	for (int i = 1; i < argc; ++i)
	{
		const std::string_view option = argv[i];
		if (option == "-ai-env")
			continue;

		const auto separator = option.find('=');
		const auto name = option.substr(0, separator);
		if (name != "-resdir" && name != "-savedir")
			throw std::runtime_error("Only -resdir and -savedir are accepted with -ai-env.");

		auto& path = name == "-resdir" ? paths.resources : paths.saves;
		const auto value = separator != std::string_view::npos
			? option.substr(separator + 1)
			: (i + 1 < argc && argv[i + 1][0] != '-' ? std::string_view(argv[++i]) : std::string_view());
		if (!path.empty() || value.empty())
			throw std::runtime_error("Specify each AI directory exactly once.");
		path = value;
	}

	if (!paths.resources.is_absolute() || !paths.saves.is_absolute())
		throw std::runtime_error("AI mode requires absolute -resdir and -savedir paths.");

	std::error_code ec;
	paths.resources = fs::canonical(paths.resources, ec);
	if (ec || !fs::is_regular_file(paths.resources / "main.pak") ||
		!fs::is_directory(paths.resources / "properties"))
	{
		throw std::runtime_error("Invalid resource directory. Expected main.pak and properties/.");
	}

	const auto requestedSaves = paths.saves.lexically_normal();
	paths.saves = fs::canonical(requestedSaves, ec);
	if (ec || !fs::is_directory(paths.saves) || fs::is_symlink(fs::symlink_status(requestedSaves)))
		throw std::runtime_error("Invalid save directory. Prepare a private, empty temporary directory.");

	// Use OS-defined temporary roots rather than trusting an environment variable.
	const size_t tempLength = confstr(_CS_DARWIN_USER_TEMP_DIR, nullptr, 0);
	std::vector<char> userTemp(tempLength);
	const bool inUserTemp = tempLength > 0 &&
		confstr(_CS_DARWIN_USER_TEMP_DIR, userTemp.data(), userTemp.size()) == tempLength &&
		Within(paths.saves, fs::canonical(userTemp.data())) &&
		!fs::equivalent(paths.saves, userTemp.data());
	const auto sharedTemp = fs::canonical("/tmp");
	const bool inSharedTemp = Within(paths.saves, sharedTemp) && !fs::equivalent(paths.saves, sharedTemp);
	struct stat info {};
	if ((!inUserTemp && !inSharedTemp) || stat(paths.saves.c_str(), &info) != 0 ||
		info.st_uid != geteuid() || (info.st_mode & 0777) != 0700 ||
		Within(paths.saves, paths.resources) || Within(paths.resources, paths.saves) ||
		!fs::is_empty(paths.saves))
	{
		throw std::runtime_error("Save directory must be private (0700), empty, under OS temp, and separate from resources.");
	}

	// Claim the directory before giving it to the engine; a second process must fail.
	if (!fs::create_directory(paths.saves / "userdata", ec))
		throw std::runtime_error("Unable to claim the AI save directory.");

	return paths;
}

Json Error(const Json& id, std::string_view code, std::string_view message,
	bool fatal = false, Json details = Json::object())
{
	return {{"version", 1}, {"id", id}, {"ok", false},
		{"error", {{"code", code}, {"message", message}, {"fatal", fatal}, {"details", details}}}};
}

Json Success(const Json& id, Json result)
{
	return {{"version", 1}, {"id", id}, {"ok", true}, {"result", std::move(result)}};
}

bool ValidId(const Json& id)
{
	if (!id.is_string())
		return false;
	const auto& value = id.get_ref<const std::string&>();
	return !value.empty() && value.size() <= 64 &&
		value.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-") == std::string::npos;
}

struct InvalidJson {};

Json ParseRequest(std::string_view line)
{
	if (line.starts_with("\xEF\xBB\xBF"))
		throw InvalidJson{};

	// Keep one key set per open object, including objects nested in arrays.
	std::vector<std::set<std::string>> keys;
	return Json::parse(line, [&](int depth, Json::parse_event_t event, Json& value)
	{
		if (depth > 64)
			throw InvalidJson{};
		if (event == Json::parse_event_t::object_start)
			keys.emplace_back();
		if (event == Json::parse_event_t::key &&
			!keys.back().insert(value.get_ref<const std::string&>()).second)
			throw InvalidJson{};
		if (event == Json::parse_event_t::object_end)
			keys.pop_back();
		return true;
	});
}

// Check the JSON number kind and range before narrowing to a native index.
bool IntegerField(const Json& object, const char* key, int64_t low, int64_t high)
{
	const auto it = object.find(key);
	if (it == object.end() || !it->is_number_integer())
		return false;
	if (it->is_number_unsigned() && it->get<uint64_t>() > static_cast<uint64_t>(high))
		return false;
	const auto value = it->get<int64_t>();
	return value >= low && value <= high;
}

constexpr int MaxStepTicks = 1000;

class Session
{
public:
	Session(int argc, char** argv) : mArgc(argc), mArgv(argv) {}
	~Session()
	{
		if (mApp)
		{
			mApp->Shutdown();
			mApp.reset();
			gLawnApp = nullptr;
			SDL_Quit();
		}
	}

	Json Request(std::string_view line)
	{
		Json request;
		try
		{
			request = ParseRequest(line);
		}
		catch (const InvalidJson&)
		{
			return Error(nullptr, "BAD_JSON", "Duplicate key, BOM, or excessive JSON nesting.");
		}
		catch (const Json::exception&)
		{
			return Error(nullptr, "BAD_JSON", "Expected one valid JSON value.");
		}

		Json id = nullptr;
		if (request.is_object() && request.contains("id") && ValidId(request["id"]))
			id = request["id"];
		if (id.is_null() || !request.contains("version") || !request["version"].is_number_integer() ||
			!request.contains("command") || !request["command"].is_string() ||
			!request.contains("args") || !request["args"].is_object())
		{
			return Error(id, "INVALID_REQUEST", "Expected version, id, command, and args.");
		}
		if (request["version"] != 1)
			return Error(id, "UNSUPPORTED_VERSION", "Unsupported protocol version.", false,
				{{"supported_versions", Json::array({1})}});
		if (request.size() != 4)
			return Error(id, "INVALID_ARGUMENT", "Unknown request field.");

		const auto& command = request["command"].get_ref<const std::string&>();
		if (command != "hello" && command != "close" && command != "reset" && command != "observe" &&
			command != "get_legal_actions" && command != "step" && command != "save_checkpoint" && command != "load_checkpoint")
			return Error(id, "UNSUPPORTED_COMMAND", "Command is not implemented.");
		const auto& args = request["args"];
		if (command == "reset")
		{
			const auto fixture = args.value("fixture", Json());
			const auto level = args.value("level", Json());
			const auto mode = args.value("mode", Json());
			const bool agent = fixture == "pool_survival_agent_10" || fixture == "pool_survival_full_10";
			const bool pool = args.size() == 2 && (
				(mode == "pool_survival_normal" && (fixture == "pool_survival_fixed_10" || agent)) ||
				((mode == "pool_survival_hard" || mode == "pool_survival_endless") && agent));
			if (!pool && (args.size() != 3 || args.value("mode", Json()) != "adventure" || !level.is_number_integer() ||
				!((level == 1 && fixture == "adventure_smoke") || (level == 4 && fixture == "adventure_multi_lane") ||
					(level == 21 && fixture == "adventure_pool"))))
				return Error(id, "INVALID_ARGUMENT", "Expected a supported Adventure or Pool Survival fixture. Hard and Endless require an agent loadout.");
		}
		else if (command == "save_checkpoint")
		{
			if (args.size() != 2 || !args.contains("episode_id") || !args["episode_id"].is_string() ||
				!IntegerField(args, "revision", 0, 9007199254740991LL))
				return Error(id, "INVALID_ARGUMENT", "Expected episode_id and revision.");
		}
		else if (command == "load_checkpoint")
		{
			if (args.size() != 1 || !args.contains("branch") || !args["branch"].is_string())
				return Error(id, "INVALID_ARGUMENT", "Expected a new branch ID.");
			const auto& branch = args["branch"].get_ref<const std::string&>();
			if (branch.size() != 32 || branch.find_first_not_of("0123456789abcdef") != std::string::npos)
				return Error(id, "INVALID_ARGUMENT", "Expected a 32 digit hex branch ID.");
		}
		else if (command != "step" && !args.empty())
			return Error(id, "INVALID_ARGUMENT", "This command takes no arguments.");
		if (command != "hello" && !mApp)
			return Error(id, "WRONG_STATE", "Send hello first.");
		if (command == "close")
		{
#ifdef PVZP_OBSERVER_TEST
			std::fprintf(stderr, "fixture-rng %zu\n", std::hash<std::string>{}(Sexy::SaveAIRandomState()));
#endif
			Research::End();
			closing = true;
			return Success(id, {{"closing", true}});
		}
		if (command != "hello")
		{
			if (command != "reset" && command != "load_checkpoint" && mAdventure.episode.empty())
				return Error(id, "WRONG_STATE", "Reset before using an episode.");
			try
			{
				if (command == "load_checkpoint")
				{
					if (!mAdventure.episode.empty())
						return Error(id, "WRONG_STATE", "Checkpoint load requires a fresh worker.");
					mAdventure.LoadCheckpoint(*mApp, "cp" + args["branch"].get<std::string>());
				}
				if (command == "save_checkpoint")
				{
					if (args["episode_id"] != mAdventure.episode || args["revision"] != mAdventure.revision)
						return Error(id, "STALE_STATE", "Episode or revision changed.");
					if (!mAdventure.CanCheckpoint(*mApp))
						return Error(id, "WRONG_STATE", "Expected an unsubmitted full49 Endless repick.");
					mAdventure.SaveCheckpoint(*mApp);
				}
				if (command == "get_legal_actions")
					return Success(id, mAdventure.LegalActions(*mApp));
				if (command == "step")
					return Step(id, args);
				if (command == "reset")
				{
					Research::Pause();
#ifdef PVZP_OBSERVER_TEST
					mApp->mAppRandSeed = 400;
					Sexy::SRand(400);
#endif
					mAdventure = {};
					mAdventure.full = args["fixture"] == "pool_survival_full_10";
					mAdventure.autonomous = mAdventure.full || args["fixture"] == "pool_survival_agent_10";
					mAdventure.ticks = args["mode"] == "adventure" ?
						mApp->ResetAIEpisode(GAMEMODE_ADVENTURE, args["level"].get<int>()) :
						mApp->ResetAIEpisode(args["mode"] == "pool_survival_endless" ? GAMEMODE_SURVIVAL_ENDLESS_STAGE_3 :
							args["mode"] == "pool_survival_hard" ?
							GAMEMODE_SURVIVAL_HARD_STAGE_3 : GAMEMODE_SURVIVAL_NORMAL_STAGE_3, 0, mAdventure.autonomous);
					mAdventure.episode = "ep" + std::to_string(++mEpisode);
				}
				if (command == "reset" || command == "load_checkpoint")
					Research::Begin(mAdventure.episode, mAdventure.ticks, command == "load_checkpoint");
				Json result = {{"observation", mAdventure.Observe(*mApp)}};
				if (command == "reset")
					result["seed"] = nullptr;
				return Success(id, std::move(result));
			}
			catch (const std::exception& error)
			{
				mApp->mLoadingFailed = true; // Never autosave a failed/partial Board.
				return Error(id, "ENGINE_ERROR", error.what(), true);
			}
		}
		if (!mApp)
		{
			try
			{
				const auto paths = PrepareSession(mArgc, mArgv);
				mApp = std::make_unique<LawnApp>();
				gLawnApp = mApp.get();
				mApp->mAIProcess = true;
				mApp->mCustomSaveDir = paths.saves.string();
				mApp->mResourceDir = paths.resources.string();
				if (!mApp->InitializeAIProcess())
					throw std::runtime_error("Engine initialization failed. See stderr.");
			}
			catch (const std::exception& error)
			{
				return Error(id, "STARTUP_FAILED", error.what(), true);
			}
		}

		return Success(id, {{"engine_version", PVZP_VERSION_PLAIN}, {"engine_build", PVZP_VERSION},
#ifdef PVZP_AI_SHOVEL_TEST
			{"engineering_fixture", "shovel_layers"},
#elif defined(PVZP_AI_FULL_TEST)
			{"engineering_fixture", "full_plants"},
#elif defined(PVZP_AI_ENDLESS_TEST)
			{"engineering_fixture", "endless_boundaries"},
#elif defined(PVZP_AI_HARD_TEST)
			{"engineering_fixture", "hard_boundaries"},
#endif
			{"state", mAdventure.State(*mApp)},
			{"adventure_levels", Json::array({1, 4, 21})},
			{"modes", Json::array({"adventure", "pool_survival_normal", "pool_survival_hard", "pool_survival_endless"})},
			{"endless_fixtures", Json::array({"pool_survival_agent_10", "pool_survival_full_10"})}, {"capabilities", Json::array({"reset", "observe", "get_legal_actions", "step", "save_checkpoint", "load_checkpoint"})},
			{"checkpoint_format", "pool-repick-v1"},
			{"hard_fixtures", Json::array({"pool_survival_agent_10", "pool_survival_full_10"})},
			{"survival_fixtures", Json::array({"pool_survival_fixed_10", "pool_survival_agent_10", "pool_survival_full_10"})},
			{"fire_cob_min_ticks", AIAdventure::MinCobTicks},
			{"plant_catalogs", {{"pool_survival_agent_10", "legacy16-v1"}, {"pool_survival_full_10", "full49-v1"}}},
			{"step_actions", Json::array({"plant", "wait", "collect_sun", "select_seeds", "shovel", "fire_cob"})}, {"max_step_ticks", MaxStepTicks}});
	}

	bool PumpWindow()
	{
		return !mApp || mApp->PumpAIWindow();
	}

	bool closing = false;

private:
	Json Step(const Json& id, const Json& args)
	{
		if (mAdventure.IsTerminal())
			return Error(id, "WRONG_STATE", "Episode ended. Reset before stepping again.");
		if (args.size() != 4 || !args.contains("episode_id") || !args["episode_id"].is_string() ||
			args["episode_id"].get_ref<const std::string&>().empty() ||
			!IntegerField(args, "revision", 0, 9007199254740991LL) ||
			!IntegerField(args, "n_ticks", 1, MaxStepTicks) || !args.contains("action") || !args["action"].is_object())
			return Error(id, "INVALID_ARGUMENT", "Expected episode_id, revision, action and 1..1000 integer n_ticks.");

		const auto& action = args["action"];
		const bool select = action.value("type", Json()) == "select_seeds";
		const bool plant = action.value("type", Json()) == "plant";
		const bool collect = action.value("type", Json()) == "collect_sun";
		const bool fire = action.value("type", Json()) == "fire_cob";
		const bool shovel = action.value("type", Json()) == "shovel";
		if (plant)
		{
			if (action.size() != 4)
				return Error(id, "INVALID_ARGUMENT", "Plant requires only type, slot, row and col.");
			for (const char* key : {"slot", "row", "col"})
				if (!IntegerField(action, key, std::numeric_limits<int>::min(), std::numeric_limits<int>::max()))
					return Error(id, "INVALID_ARGUMENT", "Plant indices must be integers in native range.");
		}
		else if (fire)
		{
			if (action.size() != 4 || !action.contains("target_id") || !action["target_id"].is_string() ||
				action["target_id"].get_ref<const std::string&>().empty() ||
				!IntegerField(action, "row", 0, 5) || !IntegerField(action, "col", 0, 8))
				return Error(id, "INVALID_ARGUMENT", "Expected cannon target_id, row 0..5 and col 0..8.");
		}
		else if (shovel)
		{
			if (action.size() != 2 || !action.contains("target_id") || !action["target_id"].is_string() ||
				action["target_id"].get_ref<const std::string&>().empty())
				return Error(id, "INVALID_ARGUMENT", "Shovel requires only type and a nonempty target_id.");
		}
		else if (collect)
		{
			if (action.size() != 2 || !action.contains("id") || !action["id"].is_string() ||
				action["id"].get_ref<const std::string&>().empty())
				return Error(id, "INVALID_ARGUMENT", "collect_sun requires only type and a nonempty string id.");
		}
		else if (select)
		{
			if (action.size() != 3 || !action.contains("seeds") || !action["seeds"].is_array() ||
				!action.contains("accept_warnings") || !action["accept_warnings"].is_boolean())
				return Error(id, "INVALID_ARGUMENT", "Expected seeds and boolean accept_warnings.");
			for (const auto& card : action["seeds"])
				if (!card.is_object() || card.size() != 2 || !card.contains("seed") || !card["seed"].is_string() ||
					!card.contains("imitates") || !(card["imitates"].is_null() || card["imitates"].is_string()))
					return Error(id, "INVALID_ARGUMENT", "Expected seed and imitates.");
		}
		else if (action.size() != 1 || action.value("type", Json()) != "wait")
			return Error(id, "INVALID_ARGUMENT", "Expected select_seeds, plant, collect_sun, fire_cob, shovel or wait with no extra fields.");

		if (args["episode_id"] != mAdventure.episode || args["revision"] != mAdventure.revision)
			return Error(id, "STALE_STATE", "Episode or revision changed.", false,
				{{"episode_id", mAdventure.episode}, {"revision", mAdventure.revision}});

		const int count = args["n_ticks"].get<int>();
		const auto phase = mAdventure.State(*mApp);
		if (select != (phase == "seed_selection") || (phase == "starting" && (collect || plant)) ||
			(fire && (!mAdventure.full || phase != "playing")) ||
			(shovel && (phase != "playing" || !mApp->IsSurvivalMode())))
			return Error(id, "WRONG_STATE", "Action unavailable in this phase.");
		Json directEvent;
		if (select)
		{
			if (const char* reason = mAdventure.TrySelect(*mApp, action))
				return Error(id, "ILLEGAL_ACTION", "Cannot select this loadout.", false, {{"reason", reason}});
		}
		else if (plant)
		{
			if (const char* reason = mAdventure.TryPlant(*mApp, action["slot"].get<int>(),
				action["row"].get<int>(), action["col"].get<int>(), directEvent))
				return Error(id, "ILLEGAL_ACTION", "Cannot plant here now.", false, {{"reason", reason}});
		}
		else if (collect)
		{
			if (const char* reason = mAdventure.TryCollectSun(*mApp, action["id"].get_ref<const std::string&>()))
				return Error(id, "ILLEGAL_ACTION", "Sun is unavailable.", false, {{"reason", reason}});
		}
		else if (shovel)
		{
			if (const char* reason = mAdventure.TryShovel(*mApp, action["target_id"].get_ref<const std::string&>(), directEvent))
				return Error(id, "ILLEGAL_ACTION", "Cannot shovel this plant.", false, {{"reason", reason}});
		}
		else if (fire)
		{
			if (const char* reason = mAdventure.TryFire(*mApp, action, count))
				return Error(id, "ILLEGAL_ACTION", "Cannot fire this cannon.", false, {{"reason", reason}});
		}
		const auto start = mAdventure.ticks;
		const char* stop = mAdventure.Advance(*mApp, count);
		Research::Flush();
		if (!directEvent.is_null())
			mAdventure.events.push_back(std::move(directEvent));
		return Success(id, {{"requested_ticks", count}, {"executed_ticks", mAdventure.ticks - start},
			{"stop_reason", stop}, {"events", mAdventure.events}, {"observation", mAdventure.Observe(*mApp)}});
	}

	int mArgc;
	char** mArgv;
	std::unique_ptr<LawnApp> mApp;
	uint64_t mEpisode = 0;
	AIAdventure mAdventure;
};

bool WriteFrame(int fd, const Json& response)
{
	const auto frame = response.dump(-1, ' ', false, Json::error_handler_t::replace) + '\n';
	std::string_view pending = frame;
	while (!pending.empty())
	{
		const auto count = write(fd, pending.data(), pending.size());
		if (count < 0 && errno == EINTR)
			continue;
		if (count <= 0)
			return false;
		pending.remove_prefix(static_cast<size_t>(count));
	}
	return true;
}

int Serve(int output, int argc, char** argv)
{
	Session session(argc, argv);
	std::string line;
	while (session.PumpWindow())
	{
		pollfd input {STDIN_FILENO, POLLIN, 0};
		const int ready = poll(&input, 1, 16);
		if (ready < 0 && errno == EINTR)
			continue;
		if (ready < 0)
			return 1;
		if (ready == 0)
			continue;

		char chunk[4096];
		const auto count = read(STDIN_FILENO, chunk, sizeof(chunk));
		if (count < 0 && errno == EINTR)
			continue;
		if (count <= 0)
			return count == 0 ? 0 : 1;

		for (ssize_t i = 0; i < count; ++i)
		{
			if (chunk[i] != '\n')
			{
				if (line.size() == MaxRequestBytes)
				{
					WriteFrame(output, Error(nullptr, "FRAME_TOO_LARGE", "Request exceeds 64 KiB.", true));
					return 1;
				}
				line += chunk[i];
				continue;
			}

			const Json response = session.Request(line);
			line.clear();
			const bool fatal = !response["ok"].get<bool>() && response["error"]["fatal"].get<bool>();
			if (!WriteFrame(output, response))
				return 1;
			if (fatal || session.closing)
				return fatal ? 1 : 0;
		}
	}
	return 0;
}
}

bool HasAIProcessOption(int argc, char** argv)
{
	for (int i = 1; i < argc; ++i)
	{
		const std::string_view option = argv[i];
		if (option == "-ai-env" || option.starts_with("-ai-env="))
			return true;
	}
	return false;
}

int RunAIProcess(int argc, char** argv)
{
	// Preserve a private handle to the protocol pipe, then route all ordinary
	// stdout writers (including library diagnostics) to stderr for this process.
	const int output = fcntl(STDOUT_FILENO, F_DUPFD_CLOEXEC, 3);
	if (output < 0)
		return 1;
	int status = 1;
	if (fcntl(output, F_SETNOSIGPIPE, 1) != -1 && dup2(STDERR_FILENO, STDOUT_FILENO) != -1)
		status = Serve(output, argc, argv);
	else
		std::perror("AI protocol pipe setup");
	close(output);
	return status;
}

#endif
