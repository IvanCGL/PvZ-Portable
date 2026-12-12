#ifdef PVZP_AI_PROCESS

#include "AIAdventure.h"
#include "Board.h"
#include "Coin.h"
#include "GridItem.h"
#include "LawnMower.h"
#include "Plant.h"
#include "SeedPacket.h"
#include "Zombie.h"

#include "LawnApp.h"
#include "CursorObject.h"
#include "MessageWidget.h"
#include "misc/MTRand.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <stdexcept>
#include <tuple>
#include <nlohmann/json.hpp>

namespace
{
using Json = nlohmann::json;

const char* TutorialName(TutorialState state)
{
	switch (state)
	{
	case TUTORIAL_LEVEL_1_PICK_UP_PEASHOOTER: return "level_1_pick_up_peashooter";
	case TUTORIAL_LEVEL_1_PLANT_PEASHOOTER: return "level_1_plant_peashooter";
	case TUTORIAL_LEVEL_1_REFRESH_PEASHOOTER: return "level_1_refresh_peashooter";
	case TUTORIAL_LEVEL_1_COMPLETED: return "level_1_completed";
	default: throw std::runtime_error("Unsupported Adventure tutorial state.");
	}
}

Board& PlayingBoard(LawnApp& app)
{
	if (!app.mBoard || app.mLoadingFailed || app.mShutdown || app.mGameMode != GAMEMODE_ADVENTURE ||
		app.mGameScene != SCENE_PLAYING || !app.mDialogList.empty() || app.mBoardResult != BOARDRESULT_NONE)
		throw std::runtime_error("Unexpected Adventure lifecycle transition.");

	auto& board = *app.mBoard;
	if (board.mLevel != 1 || board.mPaused || board.mLevelComplete || board.mLevelAwardSpawned ||
		board.mBoardFadeOutCounter >= 0 || board.mTimeStopCounter || !board.mSeedBank || !board.mCursorObject ||
		!board.mAdvice || app.mEasyPlantingCheat || !app.IsFirstTimeAdventureMode())
		throw std::runtime_error("Board left the supported first Adventure fixture.");
	TutorialName(board.mTutorialState);
	const auto& cursor = *board.mCursorObject;
	if (cursor.mCursorType != CURSOR_TYPE_NORMAL || cursor.mType != SEED_NONE ||
		cursor.mSeedBankIndex != -1 || board.mTutorialState == TUTORIAL_LEVEL_1_PLANT_PEASHOOTER)
		throw std::runtime_error("Unfinished card pickup at an AI boundary.");

	if (board.mSeedBank->mNumPackets < 1 || board.mSeedBank->mNumPackets > SEEDBANK_MAX)
		throw std::runtime_error("Invalid seed bank in Adventure 1-1.");
	for (int slot = 0; slot < board.mSeedBank->mNumPackets; ++slot)
	{
		const auto& packet = board.mSeedBank->mSeedPackets[slot];
		if ((packet.mPacketType != SEED_PEASHOOTER && packet.mPacketType != SEED_NONE) || packet.mImitaterType != SEED_NONE)
			throw std::runtime_error("Unexpected seed packet in the first Adventure fixture.");
	}
	if (board.mCurrentWave != 0 || board.mProjectiles.mSize != 0)
		throw std::runtime_error("Adventure entered unsupported combat.");
	for (auto* zombie : board.mZombies)
		if (!zombie->mDead && zombie->IsOnBoard())
			throw std::runtime_error("Combat observations are not supported.");
	for (auto* item : board.mGridItems)
		if (!item->mDead)
			throw std::runtime_error("Unsupported Adventure grid item.");
	for (auto* coin : board.mCoins)
		if (!coin->mDead && (!coin->IsSun() || !std::isfinite(coin->mPosX) || !std::isfinite(coin->mPosY)))
			throw std::runtime_error("Unexpected collectible in Adventure 1-1.");
	for (auto* plant : board.mPlants)
		if (!plant->mDead && (plant->mSeedType != SEED_PEASHOOTER || plant->mImitaterType != SEED_NONE ||
			plant->mState != STATE_NOTREADY))
			throw std::runtime_error("Unsupported plant type or state in Adventure 1-1.");
	return board;
}

// Also guard input and advice state that is intentionally absent from observations.
auto InputState(Board& board)
{
	const auto& cursor = *board.mCursorObject;
	const auto& advice = *board.mAdvice;
	return std::tuple(cursor.mCursorType, cursor.mType, cursor.mSeedBankIndex, cursor.mImitaterType,
		board.mTutorialState, board.mTutorialTimer, board.mTutorialParticleID, board.mOutOfMoneyCounter,
		board.mHelpIndex, std::to_array(board.mHelpDisplayed), advice.mDuration, advice.mMessageStyle,
		std::string(advice.mLabel), std::string(advice.mLabelNext));
}

int Rows(Board& board)
{
	return board.StageHas6Rows() ? 6 : 5;
}

// Pure checks only. Both enumeration and commit use this path before any MouseDown.
const char* PlantRejection(Board& board, int slot, int row, int col)
{
	if (slot < 0 || slot >= board.mSeedBank->mNumPackets)
		return "invalid_slot";
	if (row < 0 || row >= Rows(board) || col < 0 || col >= MAX_GRID_SIZE_X)
		return "invalid_target";

	auto& packet = board.mSeedBank->mSeedPackets[slot];
	if (packet.mPacketType == SEED_NONE)
		return "empty_slot";
	if (packet.mRefreshing)
		return "cooldown";
	if (!packet.mActive)
		return "inactive";
	if (!packet.CanPickUp())
	{
		const int cost = board.GetCurrentPlantCost(packet.mPacketType, packet.mImitaterType);
		return board.CanTakeSunMoney(cost) ? "pickup_unavailable" : "insufficient_sun";
	}
	if (board.CanPlantAt(col, row, packet.mPacketType) != PLANTING_OK)
	{
		PlantsOnLawn layers;
		board.GetPlantsOnLawn(col, row, &layers);
		return layers.mNormalPlant ? "occupied" : "terrain";
	}
	return nullptr;
}
}

Json AIAdventure::LegalActions(LawnApp& app) const
{
	Sexy::MTAutoDisallowRand noRandom;
	auto& board = PlayingBoard(app);
	const auto before = InputState(board);
	Json actions = Json::array({{{"type", "wait"}}});
	for (int slot = 0; slot < board.mSeedBank->mNumPackets; ++slot)
		for (int row = 0; row < Rows(board); ++row)
			for (int col = 0; col < MAX_GRID_SIZE_X; ++col)
				if (!PlantRejection(board, slot, row, col))
					actions.push_back({{"type", "plant"}, {"slot", slot}, {"row", row}, {"col", col}});
	if (InputState(board) != before)
		throw std::runtime_error("Legal action query changed input or advice state.");
	return {{"episode_id", episode}, {"revision", revision}, {"actions", actions}, {"selection", nullptr}};
}

const char* AIAdventure::TryPlant(LawnApp& app, int slot, int row, int col) const
{
	auto& board = PlayingBoard(app);
	{
		Sexy::MTAutoDisallowRand noRandom;
		const auto before = InputState(board);
		const char* reason = PlantRejection(board, slot, row, col);
		if (InputState(board) != before)
			throw std::runtime_error("Plant validation changed input or advice state.");
		if (reason)
			return reason;
	}

	// Center of a native 80 x 100 day-lawn cell, in unscaled Board coordinates.
	auto& packet = board.mSeedBank->mSeedPackets[slot];
	const int x = board.GridToPixelX(col, row) + 40;
	const int y = board.GridToPixelY(col, row) + 50;
	if (board.PlantingPixelToGridX(x, y, packet.mPacketType) != col ||
		board.PlantingPixelToGridY(x, y, packet.mPacketType) != row || packet.mIndex != slot)
		throw std::runtime_error("Native planting target did not round trip.");

	// These directed handlers bypass coin hit testing. After pickup, any failure
	// invalidates the worker, even if the native handler simply returned early.
	const auto count = board.mPlants.mSize;
	const auto uses = packet.mTimesUsed;
	packet.MouseDown(0, 0, 1);
	if (app.mBoard != &board || !board.mCursorObject || packet.mActive ||
		board.mCursorObject->mCursorType != CURSOR_TYPE_PLANT_FROM_BANK ||
		board.mCursorObject->mSeedBankIndex != slot || board.GetSeedTypeInCursor() != packet.mPacketType)
		throw std::runtime_error("Native seed pickup failed.");
	board.MouseDownWithPlant(x, y, 1);
	if (&PlayingBoard(app) != &board)
		throw std::runtime_error("Board changed during planting.");
	PlantsOnLawn layers;
	board.GetPlantsOnLawn(col, row, &layers);
	if (!layers.mNormalPlant || layers.mNormalPlant->mSeedType != packet.mPacketType ||
		board.mPlants.mSize != count + 1 || packet.mTimesUsed != uses + 1 || packet.mActive || !packet.mRefreshing)
		throw std::runtime_error("Native planting did not complete.");
	return nullptr;
}

void AIAdventure::Advance(LawnApp& app, int count)
{
	PlayingBoard(app);
	for (int i = 0; i < count; ++i)
	{
		// Pump events on every tick. Batch repaints independently of simulation.
		app.UpdateAITick(i % 32 == 0);
		PlayingBoard(app);
		++ticks;
	}
	++revision;
}

Json AIAdventure::Observe(LawnApp& app) const
{
	Sexy::MTAutoDisallowRand noRandom;
	auto& board = PlayingBoard(app);
	const auto plantId = [&](Plant* plant) -> Json
	{
		if (!plant)
			return nullptr;
		return episode + "-plant-" + std::to_string(board.mPlants.DataArrayGetID(plant));
	};
	Json plants = Json::array();
	for (auto* plant : board.mPlants)
	{
		if (plant->mDead)
			continue;
		// An idle Peashooter uses STATE_NOTREADY, not a seed packet cooldown.
		plants.push_back({{"id", plantId(plant)}, {"type", "peashooter"}, {"imitates", nullptr},
			{"row", plant->mRow}, {"col", plant->mPlantCol}, {"hp", plant->mPlantHealth},
			{"state", "idle"}, {"asleep", plant->mIsAsleep}});
	}

	const int rows = Rows(board);
	Json terrain = Json::array(), occupancy = Json::array();
	for (int row = 0; row < rows; ++row)
	{
		Json terrainRow = Json::array(), occupancyRow = Json::array();
		for (int col = 0; col < MAX_GRID_SIZE_X; ++col)
		{
			const auto square = board.mGridSquareType[col][row];
			const char* type = "blocked";
			if (board.mPlantRow[row] != PLANTROW_DIRT && square != GRIDSQUARE_DIRT && square != GRIDSQUARE_NONE)
				type = square == GRIDSQUARE_POOL ? "water" : (board.StageHasRoof() ? "roof" : "grass");
			terrainRow.push_back(type);
			PlantsOnLawn layers;
			board.GetPlantsOnLawn(col, row, &layers);
			occupancyRow.push_back({{"base", plantId(layers.mUnderPlant)}, {"main", plantId(layers.mNormalPlant)},
				{"armor", plantId(layers.mPumpkinPlant)}, {"overlay", plantId(layers.mFlyingPlant)}});
		}
		terrain.push_back(std::move(terrainRow));
		occupancy.push_back(std::move(occupancyRow));
	}

	Json packets = Json::array(), sun = Json::array(), mowers = Json::array();
	for (int slot = 0; slot < board.mSeedBank->mNumPackets; ++slot)
	{
		const auto& packet = board.mSeedBank->mSeedPackets[slot];
		const bool empty = packet.mPacketType == SEED_NONE;
		packets.push_back({{"slot", slot}, {"seed", empty ? Json(nullptr) : Json("peashooter")},
			{"imitates", nullptr}, {"cost_sun", empty ? Json(nullptr) : Json(board.GetCurrentPlantCost(packet.mPacketType, packet.mImitaterType))},
			{"cooldown_ticks", packet.mRefreshing ? std::max(0, packet.mRefreshTime - packet.mRefreshCounter + 1) : 0},
			{"active", packet.mActive}});
	}
	for (auto* coin : board.mCoins)
	{
		if (coin->mDead || coin->mIsBeingCollected)
			continue;
		// A sky sun ages once per tick. Include its birth tick to disambiguate
		// eventual wraparound of the native 16-bit slot generation.
		sun.push_back({{"id", episode + "-sun-" + std::to_string(board.mCoins.DataArrayGetID(coin)) +
			"-" + std::to_string(ticks - coin->mCoinAge)},
			{"x_px", coin->mPosX}, {"y_px", coin->mPosY}, {"value_sun", coin->GetSunValue()}});
	}
	for (auto* mower : board.mLawnMowers)
	{
		if (mower->mDead || !mower->mVisible)
			continue;
		if (mower->mMowerType != LAWNMOWER_LAWN || !std::isfinite(mower->mPosX) || !std::isfinite(mower->mPosY))
			throw std::runtime_error("Unexpected mower in the first Adventure fixture.");
		const char* state;
		switch (mower->mMowerState)
		{
		case MOWER_ROLLING_IN: state = "rolling_in"; break;
		case MOWER_READY: state = "available"; break;
		case MOWER_TRIGGERED: state = "running"; break;
		case MOWER_SQUISHED: state = "spent"; break;
		default: throw std::runtime_error("Unknown mower state.");
		}
		mowers.push_back({{"id", episode + "-mower-" + std::to_string(board.mLawnMowers.DataArrayGetID(mower))},
			{"row", mower->mRow}, {"x_px", mower->mPosX}, {"y_px", mower->mPosY}, {"type", "lawn"}, {"state", state}});
	}
	const auto byId = [](const Json& a, const Json& b) { return a["id"] < b["id"]; };
	std::sort(plants.begin(), plants.end(), byId);
	std::sort(sun.begin(), sun.end(), byId);
	std::sort(mowers.begin(), mowers.end(), byId);
	return {{"episode_id", episode}, {"revision", revision}, {"mode", "adventure"}, {"phase", "playing"}, {"tick", ticks},
		{"adventure_level", board.mLevel}, {"survival_stage", nullptr},
		{"tutorial", TutorialName(board.mTutorialState)},
		{"board", {{"rows", rows}, {"cols", MAX_GRID_SIZE_X}, {"terrain", terrain}, {"occupancy", occupancy}, {"features", Json::array()}}},
		{"sun", {{"balance", board.mSunMoney}, {"pending", board.CountSunBeingCollected()}}},
		{"plants", plants}, {"zombies", Json::array()}, {"seed_packets", packets}, {"collectible_sun", sun}, {"mowers", mowers},
		{"wave", {{"spawned", board.mCurrentWave}, {"total", board.mNumWaves}, {"flags_completed", nullptr}}},
		{"terminal", {{"done", board.mLevelComplete}, {"outcome", nullptr}}}, {"seed_selection", nullptr}};
}

#endif
