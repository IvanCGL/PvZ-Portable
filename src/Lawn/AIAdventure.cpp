#ifdef PVZP_AI_PROCESS

#include "AIAdventure.h"
#include "Board.h"
#include "Coin.h"
#include "Cutscene.h"
#include "Widget/SeedChooserScreen.h"
#include "GridItem.h"
#include "LawnMower.h"
#include "Plant.h"
#include "Projectile.h"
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
#include <vector>

namespace
{
using Json = nlohmann::json;

constexpr std::array PoolDeck = {SEED_PEASHOOTER, SEED_SUNFLOWER, SEED_CHERRYBOMB,
	SEED_WALLNUT, SEED_LILYPAD, SEED_REPEATER};

// All supported Adventure boards are flat. Use the same native pitch for
// exported geometry and targeting, including the shorter six-row cells.
struct Geometry
{
	int left, top, width, height;
	explicit Geometry(Board& board) :
		left(board.GridToPixelX(0, 0)), top(board.GridToPixelY(0, 0)),
		width(board.GridToPixelX(1, 0) - left), height(board.GridToPixelY(0, 1) - top) {}
};

const char* TutorialName(TutorialState state)
{
	switch (state)
	{
	case TUTORIAL_OFF: return "off";
	case TUTORIAL_MORESUN_PICK_UP_SUNFLOWER: return "more_sun_pick_up_sunflower";
	case TUTORIAL_MORESUN_PLANT_SUNFLOWER: return "more_sun_plant_sunflower";
	case TUTORIAL_MORESUN_REFRESH_SUNFLOWER: return "more_sun_refresh_sunflower";
	case TUTORIAL_MORESUN_COMPLETED: return "more_sun_completed";
	case TUTORIAL_LEVEL_1_PICK_UP_PEASHOOTER: return "level_1_pick_up_peashooter";
	case TUTORIAL_LEVEL_1_PLANT_PEASHOOTER: return "level_1_plant_peashooter";
	case TUTORIAL_LEVEL_1_REFRESH_PEASHOOTER: return "level_1_refresh_peashooter";
	case TUTORIAL_LEVEL_1_COMPLETED: return "level_1_completed";
	default: throw std::runtime_error("Unsupported Adventure tutorial state.");
	}
}

const char* SeedName(SeedType type)
{
	switch (type)
	{
	case SEED_PEASHOOTER: return "peashooter";
	case SEED_SUNFLOWER: return "sunflower";
	case SEED_CHERRYBOMB: return "cherry_bomb";
	case SEED_WALLNUT: return "wall_nut";
	case SEED_LILYPAD: return "lily_pad";
	case SEED_REPEATER: return "repeater";
	default: throw std::runtime_error("Unsupported Adventure seed.");
	}
}

const char* PlantStatus(const Plant& plant)
{
	switch (plant.mSeedType)
	{
	case SEED_LILYPAD: return plant.mState == STATE_LILYPAD_INVULNERABLE ? "invulnerable" : "idle";
	case SEED_REPEATER:
	case SEED_PEASHOOTER: return plant.mShootingCounter > 0 ? "shooting" : "idle";
	case SEED_SUNFLOWER: return plant.mEatenFlashCountdown > 0 ? "flashing" : "idle";
	case SEED_CHERRYBOMB: return "arming";
	case SEED_WALLNUT:
		if (plant.mPlantHealth < plant.mPlantMaxHealth / 3)
			return "heavily_cracked";
		return plant.mPlantHealth < plant.mPlantMaxHealth * 2 / 3 ? "cracked" : "idle";
	default: throw std::runtime_error("Unsupported Adventure plant.");
	}
}

const char* ZombieName(ZombieType type)
{
	switch (type)
	{
	case ZOMBIE_NORMAL: return "normal";
	case ZOMBIE_FLAG: return "flag";
	case ZOMBIE_TRAFFIC_CONE: return "conehead";
	default: throw std::runtime_error("Unsupported Adventure zombie.");
	}
}

CoinType LevelAward(const Board& board)
{
	return board.mLevel == 4 ? COIN_SHOVEL : COIN_FINAL_SEED_PACKET;
}

const char* ZombieState(const Zombie& zombie)
{
	if (zombie.mFromWave == Zombie::ZOMBIE_WAVE_WINNER)
		return "entering_house";
	switch (zombie.mZombiePhase)
	{
	case PHASE_ZOMBIE_NORMAL:
		if (!zombie.mHasHead)
			return "headless";
		return zombie.mIsEating ? "eating" : "walking";
	case PHASE_RISING_FROM_GRAVE: return "rising";
	case PHASE_ZOMBIE_DYING: return "dying";
	case PHASE_ZOMBIE_BURNED: return "burned";
	case PHASE_ZOMBIE_MOWERED: return "mowered";
	default: throw std::runtime_error("Unsupported Adventure zombie phase.");
	}
}

Board& EpisodeBoard(LawnApp& app)
{
	if (!app.mBoard || app.mLoadingFailed || app.mShutdown || app.mGameMode != GAMEMODE_ADVENTURE ||
		!app.mDialogList.empty())
		throw std::runtime_error("Unexpected Adventure lifecycle transition.");

	auto& board = *app.mBoard;
	const bool lost = app.mBoardResult == BOARDRESULT_LOST && app.mGameScene == SCENE_ZOMBIES_WON;
	const bool playing = app.mBoardResult == BOARDRESULT_NONE && app.mGameScene == SCENE_PLAYING;
	const bool awarded = app.mBoardResult == BOARDRESULT_WON && app.mGameScene == SCENE_PLAYING;
	if ((!playing && !lost && !awarded) || board.mLevelAwardSpawned != awarded ||
		(board.mBoardFadeOutCounter >= 0 && !awarded) || (board.mLevelComplete && !awarded))
		throw std::runtime_error("Inconsistent Adventure result or scene.");
	if ((board.mLevel != 1 && board.mLevel != 4 && board.mLevel != 21) || board.mPaused || board.mTimeStopCounter || !board.mSeedBank || !board.mCursorObject ||
		!board.mAdvice || app.mEasyPlantingCheat || !app.IsFirstTimeAdventureMode())
		throw std::runtime_error("Board left the supported first Adventure fixture.");
	TutorialName(board.mTutorialState);
	const auto& cursor = *board.mCursorObject;
	if (cursor.mCursorType != CURSOR_TYPE_NORMAL || cursor.mType != SEED_NONE ||
		cursor.mSeedBankIndex != -1 || board.mTutorialState == TUTORIAL_LEVEL_1_PLANT_PEASHOOTER ||
		board.mTutorialState == TUTORIAL_MORESUN_PLANT_SUNFLOWER)
		throw std::runtime_error("Unfinished card pickup at an AI boundary.");

	if (board.mSeedBank->mNumPackets != (board.mLevel == 21 ? 6 : board.mLevel))
		throw std::runtime_error("Invalid Adventure seed bank.");
	for (int slot = 0; slot < board.mSeedBank->mNumPackets; ++slot)
	{
		const auto& packet = board.mSeedBank->mSeedPackets[slot];
		SeedName(packet.mPacketType);
		if (packet.mPacketType != PoolDeck[slot] || packet.mImitaterType != SEED_NONE)
			throw std::runtime_error("Unexpected seed packet in the first Adventure fixture.");
	}
	for (auto* shot : board.mProjectiles)
		if (!shot->mDead && shot->mProjectileType != PROJECTILE_PEA)
			throw std::runtime_error("Unexpected Adventure projectile.");
	for (auto* zombie : board.mZombies)
	{
		if (zombie->mDead || !zombie->IsOnBoard())
			continue;
		ZombieName(zombie->mZombieType);
		if ((board.mLevel == 1 && zombie->mZombieType != ZOMBIE_NORMAL) ||
			!std::isfinite(zombie->mPosX) || !std::isfinite(zombie->mPosY))
			throw std::runtime_error("Unexpected Adventure zombie.");
		ZombieState(*zombie);
	}
	for (auto* item : board.mGridItems)
		if (!item->mDead)
			throw std::runtime_error("Unsupported Adventure grid item.");
	for (auto* coin : board.mCoins)
		if (!coin->mDead && ((!coin->IsSun() && !(board.mLevel == 21 && coin->IsMoney()) && !(awarded && coin->mType == LevelAward(board))) ||
			!std::isfinite(coin->mPosX) || !std::isfinite(coin->mPosY)))
			throw std::runtime_error("Unexpected Adventure collectible.");
	for (auto* plant : board.mPlants)
	{
		if (plant->mDead)
			continue;
		SeedName(plant->mSeedType);
		if ((board.mLevel == 1 && plant->mSeedType != SEED_PEASHOOTER) ||
			plant->mImitaterType != SEED_NONE || (plant->mState != STATE_NOTREADY &&
			!(plant->mSeedType == SEED_LILYPAD && plant->mState == STATE_LILYPAD_INVULNERABLE)))
			throw std::runtime_error("Unsupported Adventure plant type or state.");
	}
	return board;
}

bool CanHit(Coin& coin)
{
	HitResult hit;
	return coin.MouseHitTest(static_cast<int>(coin.mPosX) + coin.mWidth / 2,
		static_cast<int>(coin.mPosY) + coin.mHeight / 2, &hit) && hit.mObject == &coin;
}

// Build the same read-only, ID-ordered view for observation, query and commit.
auto CollectibleSuns(Board& board, const AIAdventure& game)
{
	std::vector<std::pair<std::string, Coin*>> result;
	for (auto* coin : board.mCoins)
	{
		if (coin->mDead || !coin->IsSun() || !CanHit(*coin))
			continue;
		// Include birth tick to disambiguate native slot generation wraparound.
		result.emplace_back(game.episode + "-sun-" + std::to_string(board.mCoins.DataArrayGetID(coin)) +
			"-" + std::to_string(game.ticks - coin->mCoinAge), coin);
	}
	std::sort(result.begin(), result.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
	return result;
}

void AcknowledgeAward(Board& board)
{
	if (board.mBoardFadeOutCounter >= 0)
		return;
	Coin* award = nullptr;
	for (auto* coin : board.mCoins)
	{
		if (coin->mDead)
			continue;
		// Native FadeOutLevel sweeps all sun, including in-flight tokens. Let
		// explicit pickups finish and unattended tokens expire before the fade.
		if (coin->IsSun())
			return;
		if (coin->mType == LevelAward(board))
			award = coin;
	}
	if (!award)
		throw std::runtime_error("Missing Adventure level reward.");
	if (!award->mHitGround)
		return;
	if (!CanHit(*award))
		throw std::runtime_error("Adventure reward is unavailable.");
	award->MouseDown(0, 0, 1);
	if (!award->mIsBeingCollected || board.mBoardFadeOutCounter < 0)
		throw std::runtime_error("Native reward pickup failed to begin the fade.");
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
	if (board.HasLevelAwardDropped())
		return "finishing";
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
		return layers.mNormalPlant || (layers.mUnderPlant && packet.mPacketType == SEED_LILYPAD) ? "occupied" : "terrain";
	}
	return nullptr;
}
}

void AIAdventure::AdvancePoolIntro(LawnApp& app)
{
	auto& scene = *app.mBoard->mCutScene;
	if (scene.IsShowingCrazyDave() && app.mCrazyDaveMessageIndex != -1)
	{
		scene.KeyDown(KeyCode::KEYCODE_RETURN);
		return;
	}
	if (!scene.mSeedChoosing)
		return;

	auto& chooser = *app.mSeedChooserScreen;
	if (!chooser.mMouseVisible || chooser.mChooseState != CHOOSE_NORMAL ||
		app.mBoard->mSeedBank->mNumPackets != static_cast<int>(PoolDeck.size()))
		throw std::runtime_error("Unexpected pool seed chooser.");
	if (chooser.mSeedsInFlight)
		return;
	if (chooser.mSeedsInBank < static_cast<int>(PoolDeck.size()))
	{
		const auto seed = PoolDeck.at(chooser.mSeedsInBank);
		auto& card = chooser.mChosenSeeds[seed];
		if (!app.HasSeedType(seed) || chooser.SeedNotAllowedToPick(seed) ||
			chooser.SeedNotAllowedDuringTrial(seed) || card.mSeedState != SEED_IN_CHOOSER)
			throw std::runtime_error("Pool fixture seed is unavailable.");
		chooser.ClickedSeedInChooser(card);
		return;
	}
	for (int slot = 0; slot < chooser.mSeedsInBank; ++slot)
		if (chooser.FindSeedInBank(slot) != PoolDeck.at(slot))
			throw std::runtime_error("Pool deck order changed during selection.");
	chooser.OnStartButton();
}

std::string AIAdventure::State(const LawnApp& app) const
{
	if (episode.empty())
		return "ready";
	if (IsTerminal())
		return finalObservation.at("phase").get<std::string>();
	if (app.mBoardResult == BOARDRESULT_LOST)
		return "lost";
	if (app.mBoard && app.mBoardResult == BOARDRESULT_WON)
		return app.mBoard->mLevelComplete ? "won" : "finishing";
	return "playing";
}

Json AIAdventure::LegalActions(LawnApp& app) const
{
	if (IsTerminal())
		return {{"episode_id", episode}, {"revision", revision}, {"actions", Json::array()}, {"selection", nullptr}};
	Sexy::MTAutoDisallowRand noRandom;
	auto& board = EpisodeBoard(app);
	const auto before = InputState(board);
	Json actions = Json::array({{{"type", "wait"}}});
	for (int slot = 0; slot < board.mSeedBank->mNumPackets; ++slot)
		for (int row = 0; row < Rows(board); ++row)
			for (int col = 0; col < MAX_GRID_SIZE_X; ++col)
				if (!PlantRejection(board, slot, row, col))
					actions.push_back({{"type", "plant"}, {"slot", slot}, {"row", row}, {"col", col}});
	for (const auto& [id, coin] : CollectibleSuns(board, *this))
		actions.push_back({{"type", "collect_sun"}, {"id", id}});
	if (InputState(board) != before)
		throw std::runtime_error("Legal action query changed input or advice state.");
	return {{"episode_id", episode}, {"revision", revision}, {"actions", actions}, {"selection", nullptr}};
}

const char* AIAdventure::TryPlant(LawnApp& app, int slot, int row, int col) const
{
	auto& board = EpisodeBoard(app);
	{
		Sexy::MTAutoDisallowRand noRandom;
		const auto before = InputState(board);
		const char* reason = PlantRejection(board, slot, row, col);
		if (InputState(board) != before)
			throw std::runtime_error("Plant validation changed input or advice state.");
		if (reason)
			return reason;
	}

	const Geometry grid(board);
	auto& packet = board.mSeedBank->mSeedPackets[slot];
	const int x = board.GridToPixelX(col, row) + grid.width / 2;
	const int y = board.GridToPixelY(col, row) + grid.height / 2;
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
	if (&EpisodeBoard(app) != &board)
		throw std::runtime_error("Board changed during planting.");
	PlantsOnLawn layers;
	board.GetPlantsOnLawn(col, row, &layers);
	Plant* placed = packet.mPacketType == SEED_LILYPAD ? layers.mUnderPlant : layers.mNormalPlant;
	if (!placed || placed->mSeedType != packet.mPacketType ||
		board.mPlants.mSize != count + 1 || packet.mTimesUsed != uses + 1 || packet.mActive || !packet.mRefreshing)
		throw std::runtime_error("Native planting did not complete.");
	return nullptr;
}

const char* AIAdventure::TryCollectSun(LawnApp& app, const std::string& id) const
{
	auto& board = EpisodeBoard(app);
	for (const auto& [candidate, coin] : CollectibleSuns(board, *this))
	{
		if (candidate != id)
			continue;
		coin->MouseDown(0, 0, 1);
		if (app.mBoard != &board || !coin->mIsBeingCollected)
			throw std::runtime_error("Native sun pickup failed.");
		return nullptr;
	}
	return "sun_unavailable";
}

const char* AIAdventure::Advance(LawnApp& app, int count)
{
	auto& board = EpisodeBoard(app);
	const bool finishing = board.mLevelAwardSpawned;
	const char* stop = "budget";
	for (int i = 0; i < count; ++i)
	{
		if (finishing)
			AcknowledgeAward(board);
		// Pump events on every tick. Batch repaints independently of simulation.
		app.UpdateAITick(i % 32 == 0);
		if (&EpisodeBoard(app) != &board)
			throw std::runtime_error("Board changed during the Adventure step.");
		++ticks;
		if (board.mLevelComplete || app.mBoardResult == BOARDRESULT_LOST)
		{
			++revision;
			finalObservation = Observe(app);
			app.KillBoard();
			return "terminal";
		}
		if (!finishing && board.mLevelAwardSpawned)
		{
			stop = "finishing";
			break;
		}
	}
	++revision;
	return stop;
}

Json AIAdventure::Observe(LawnApp& app) const
{
	if (IsTerminal())
		return finalObservation;
	Sexy::MTAutoDisallowRand noRandom;
	auto& board = EpisodeBoard(app);
	const auto phase = State(app);
	const bool done = phase == "won" || phase == "lost";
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
		plants.push_back({{"id", plantId(plant)}, {"type", SeedName(plant->mSeedType)}, {"imitates", nullptr},
			{"row", plant->mRow}, {"col", plant->mPlantCol}, {"hp", plant->mPlantHealth},
			{"state", PlantStatus(*plant)}, {"asleep", plant->mIsAsleep}});
	}
	const Geometry grid(board);
	Json zombies = Json::array();
	for (auto* zombie : board.mZombies)
	{
		if (zombie->mDead || !zombie->IsOnBoard())
			continue;
		const auto body = zombie->GetZombieRect();
		const double center = body.mX + body.mWidth * 0.5;
		const char* water = zombie->mZombieHeight == HEIGHT_IN_TO_POOL ? "entering" :
			zombie->mZombieHeight == HEIGHT_OUT_OF_POOL ? "leaving" : zombie->mInPool ? "in_pool" : "dry";
		zombies.push_back({{"id", episode + "-zombie-" + std::to_string(board.mZombies.DataArrayGetID(zombie))},
			{"type", ZombieName(zombie->mZombieType)}, {"row", zombie->mRow}, {"x_px", zombie->mPosX}, {"y_px", zombie->mPosY},
			{"body_x_px", center}, {"body_col", (center - grid.left) / grid.width - 0.5},
			{"water", water}, {"state", ZombieState(*zombie)}, {"health", {{"body", zombie->mBodyHealth}, {"helmet", zombie->mHelmHealth},
				{"shield", zombie->mShieldHealth}, {"flying", zombie->mFlyingHealth}}}});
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
		packets.push_back({{"slot", slot}, {"seed", SeedName(packet.mPacketType)},
			{"imitates", nullptr}, {"cost_sun", board.GetCurrentPlantCost(packet.mPacketType, packet.mImitaterType)},
			{"cooldown_ticks", packet.mRefreshing ? std::max(0, packet.mRefreshTime - packet.mRefreshCounter + 1) : 0},
			{"active", packet.mActive}});
	}
	for (const auto& [id, coin] : CollectibleSuns(board, *this))
	{
		sun.push_back({{"id", id}, {"x_px", coin->mPosX}, {"y_px", coin->mPosY}, {"value_sun", coin->GetSunValue()}});
		if (board.mLevel != 1)
			sun.back()["source"] = coin->mCoinMotion == COIN_MOTION_FROM_PLANT ? "plant" : "sky";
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
	std::sort(zombies.begin(), zombies.end(), byId);
	std::sort(mowers.begin(), mowers.end(), byId);
	return {{"episode_id", episode}, {"revision", revision}, {"mode", "adventure"}, {"phase", phase}, {"tick", ticks},
		{"adventure_level", board.mLevel}, {"survival_stage", nullptr},
		{"tutorial", TutorialName(board.mTutorialState)},
		{"board", {{"rows", rows}, {"cols", MAX_GRID_SIZE_X},
			{"geometry", {{"left_px", grid.left}, {"top_px", grid.top}, {"cell_width_px", grid.width},
				{"cell_height_px", grid.height}}}, {"terrain", terrain}, {"occupancy", occupancy}, {"features", Json::array()}}},
		{"sun", {{"balance", board.mSunMoney}, {"pending", board.CountSunBeingCollected()}}},
		{"plants", plants}, {"zombies", zombies}, {"seed_packets", packets}, {"collectible_sun", sun}, {"mowers", mowers},
		{"wave", {{"spawned", board.mCurrentWave}, {"total", board.mNumWaves}, {"flags_completed", nullptr}}},
		{"terminal", {{"done", done}, {"outcome", done ? Json(phase) : Json(nullptr)}}}, {"seed_selection", nullptr}};
}

#endif
