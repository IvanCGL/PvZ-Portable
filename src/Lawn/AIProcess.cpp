#ifdef PVZP_AI_PROCESS

#include "AIProcess.h"

#include "LawnApp.h"
#include "ProjectVersion.h"

#include <SDL3/SDL.h>
#include <nlohmann/json.hpp>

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
		if (command != "hello" && command != "close")
			return Error(id, "UNSUPPORTED_COMMAND", "Command is unavailable in the handshake build.");
		if (!request["args"].empty())
			return Error(id, "INVALID_ARGUMENT", "This command takes no arguments.");
		if (command == "close")
		{
			if (!mApp)
				return Error(id, "WRONG_STATE", "Send hello before close.");
			closing = true;
			return Success(id, {{"closing", true}});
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
			{"state", "ready"}, {"modes", Json::array()}, {"capabilities", Json::array()}, {"max_step_ticks", 1000}});
	}

	bool PumpWindow()
	{
		return !mApp || mApp->PumpAIWindow();
	}

	bool closing = false;

private:
	int mArgc;
	char** mArgv;
	std::unique_ptr<LawnApp> mApp;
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
