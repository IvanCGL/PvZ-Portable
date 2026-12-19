#ifdef PVZP_AI_PROCESS

#include "AIAdventure.h"
#include "Board.h"
#include "Challenge.h"
#include "Cutscene.h"
#include "System/PlayerInfo.h"
#include "System/PoolEffect.h"
#include "Widget/GameButton.h"
#include "LawnApp.h"
#include "ProjectVersion.h"
#include "SeedPacket.h"
#include "System/SaveGame.h"
#include "Widget/SeedChooserScreen.h"
#include "misc/MTRand.h"

#include <filesystem>
#include <fstream>
#include <set>
#include <stdexcept>

namespace
{
using Json = nlohmann::json;
namespace fs = std::filesystem;

// The transport never accepts a path. Only the controller copies complete bundles
// between this private session and persistent storage.
fs::path File(const LawnApp& app, const char* name)
{
	const auto path = fs::path(app.mCustomSaveDir) / name;
	if (fs::is_symlink(path))
		throw std::runtime_error("Invalid checkpoint file.");
	return path;
}

void Require(bool valid)
{
	if (!valid)
		throw std::runtime_error("Invalid or incomplete Endless checkpoint.");
}

// V4 owns the native object arrays and their generation counters. These
// fields belong to the active widgets / intro, outside those arrays.
void SyncHandoff(Json& data, LawnApp& app, bool loading)
{
	auto& board = *app.mBoard;
	auto& chooser = *app.mSeedChooserScreen;
	auto& scene = *board.mCutScene;
	auto field = [&](const char* name, auto& value) {
		if (loading)
			data.at(name).get_to(value);
		else
			data[name] = value;
	};
	field("result", app.mBoardResult);
	field("app_seed", app.mAppRandSeed);
	field("updates", app.mUpdateCount);
	field("app_counter", app.mAppCounter);
	field("pool_counter", app.mPoolEffect->mPoolCounter);
	field("menu_hidden", board.mMenuButton->mBtnNoDraw);
	field("coins", app.mPlayerInfo->mCoins);
	field("record", app.mPlayerInfo->mChallengeRecords[app.GetCurrentChallengeIndex()]);
	if (loading)
		Require(data.at("player_id") == app.mPlayerInfo->mId);
	else
		data["player_id"] = app.mPlayerInfo->mId;
	// Native Foley variations draw from the same stream as gameplay.
	for (int i = 0; i < static_cast<int>(FoleyType::NUM_FOLEY); ++i)
		field(("variation_" + std::to_string(i)).c_str(), app.mSoundSystem->mFoleyTypeData[i].mLastVariationPlayed);
	// Board::LoadGame normally resets these two V4 timestamps to SDL time.
	field("draw_start", board.mStartDrawTime);
	field("interval_start", board.mIntervalDrawTime);
	field("draw_count", board.mDrawCount);
	field("interval_count", board.mIntervalDrawCountStart);
	field("board_updates", board.mBoardUpdateCounter);
	field("widget_updates", board.mUpdateCnt);
	field("chooser_age", chooser.mSeedChooserAge);
	field("chooser_updates", chooser.mUpdateCnt);
	field("intro", scene.mCutsceneTime);
	field("sod", scene.mSodTime);
	field("graves", scene.mGraveStoneTime);
	field("ready", scene.mReadySetPlantTime);
	field("fog", scene.mFogTime);
	field("boss", scene.mBossTime);
	field("dave", scene.mCrazyDaveTime);
	field("mowers", scene.mLawnMowerTime);
	field("dialog", scene.mCrazyDaveDialogStart);
	field("street", scene.mPlacedZombies);
	field("items", scene.mPlacedLawnItems);
	if (loading)
	{
		board.Move(data.at("board_x"), data.at("board_y"));
		chooser.Move(data.at("chooser_x"), data.at("chooser_y"));
	}
	else
	{
		data["board_x"] = board.mX;
		data["board_y"] = board.mY;
		data["chooser_x"] = chooser.mX;
		data["chooser_y"] = chooser.mY;
	}
	auto& cards = data["chooser"];
	for (int i = 0; i < NUM_SEEDS_IN_CHOOSER; ++i)
	{
		auto& seed = chooser.mChosenSeeds[i];
		Require(seed.mSeedType == i);
		if (loading)
		{
			auto& row = cards.at(i);
			Require(row.at(0) == i);
			row.at(1).get_to(seed.mRefreshing);
			row.at(2).get_to(seed.mRefreshCounter);
			row.at(3).get_to(seed.mImitaterType);
		}
		else
			cards.push_back({i, seed.mRefreshing, seed.mRefreshCounter, seed.mImitaterType});
	}
}
}

bool AIAdventure::CanCheckpoint(LawnApp& app) const
{
	if (!full || !autonomous || !aiming.is_null() || !app.mBoard ||
		app.mGameMode != GAMEMODE_SURVIVAL_ENDLESS_STAGE_3 || State(app) != "seed_selection")
		return false;
	auto& board = EpisodeBoard(app);
	const int stage = board.mChallenge->mSurvivalStage;
	auto* chooser = app.mSeedChooserScreen.get();
	return stage > 0 && board.GetSurvivalFlagsCompleted() == stage * 2 && board.mCurrentWave == 0 &&
		deck.size() == 10 && chooser && chooser->mMouseVisible && chooser->mChooseState == CHOOSE_NORMAL &&
		!chooser->mSeedsInFlight && !chooser->mSeedsInBank;
}

void AIAdventure::SaveCheckpoint(LawnApp& app) const
{
	Require(CanCheckpoint(app));
	const auto random = Sexy::SaveAIRandomState();
	Json data = {{"format", 1}, {"build", PVZP_VERSION}, {"mode", app.mGameMode}, {"stage", app.mBoard->mChallenge->mSurvivalStage},
		{"episode", episode}, {"revision", revision}, {"ticks", ticks}, {"deck", deck}, {"imitates", imitates},
		{"random", Json::binary(std::vector<uint8_t>(random.begin(), random.end()))}};
	SyncHandoff(data, app, false);
	Require(LawnSaveGame(app.mBoard, File(app, "boundary.v4").string()));
	std::ofstream out(File(app, "handoff.cbor"), std::ios::binary | std::ios::trunc);
	Json::to_cbor(data, out);
	out.close();
	Require(out.good() && Sexy::SaveAIRandomState() == random);
}

void AIAdventure::LoadCheckpoint(LawnApp& app, const std::string& branch)
{
	std::ifstream in(File(app, "handoff.cbor"), std::ios::binary);
	Require(in.good());
	auto data = Json::from_cbor(in);
	Require(data.at("format") == 1 && data.at("build") == PVZP_VERSION &&
		data.at("mode") == GAMEMODE_SURVIVAL_ENDLESS_STAGE_3 && data.at("episode") != branch);
	episode = branch;
	autonomous = full = true;
	data.at("ticks").get_to(ticks);
	data.at("revision").get_to(revision);
	data.at("deck").get_to(deck);
	data.at("imitates").get_to(imitates);
	Require(deck.size() == 10 && std::set<SeedType>(deck.begin(), deck.end()).size() == 10);
	for (auto seed : deck)
		Require(seed >= SEED_PEASHOOTER && seed < NUM_SEEDS_IN_CHOOSER &&
			(seed != SEED_IMITATER || (imitates >= SEED_PEASHOOTER && imitates < SEED_GATLINGPEA)));

	app.PrepareAIProfile(GAMEMODE_SURVIVAL_ENDLESS_STAGE_3, 0);
	app.mGameMode = GAMEMODE_SURVIVAL_ENDLESS_STAGE_3;
	app.mFirstTimeGameSelector = false;
	app.MakeNewBoard();
	auto& board = *app.mBoard;
	Require(board.LoadGame(File(app, "boundary.v4").string()));
	Require(data.at("stage") == board.mChallenge->mSurvivalStage && board.mSeedBank->mNumPackets == 10);
	// LawnLoadGame sets PLAYING. Reattach the native chooser without calling
	// InitSurvivalStage, which would generate a different street and waves.
	app.mGameScene = SCENE_LEVEL_INTRO;
	// InitSurvivalStage already replaced packet types with SEED_NONE after
	// transferring counters. Do not let the constructor index those packets.
	board.mSeedBank->mNumPackets = 0;
	app.ShowSeedChooserScreen();
	board.mSeedBank->mNumPackets = 10;
	SyncHandoff(data, app, true);
	// PreloadResources calls PlaceStreetZombies. Install the native placement
	// latch first so this call cannot allocate a second preview.
	Require(board.mCutScene->mPlacedZombies);
	const auto preloadTime = board.mPreloadTime;
	board.mCutScene->PreloadResources();
	board.mPreloadTime = preloadTime;
	board.mCutScene->StartSeedChooser();
	const auto& random = data.at("random").get_binary();
	Require(Sexy::RestoreAIRandomState(std::string(random.begin(), random.end())));
	Require(CanCheckpoint(app));
}
#endif
