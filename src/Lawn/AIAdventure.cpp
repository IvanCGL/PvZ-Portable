#ifdef PVZP_AI_PROCESS

#include "MechanicsObserver.h"
#include "AIAdventure.h"
#include "Board.h"
#include "Coin.h"
#include "Challenge.h"
#include "Cutscene.h"
#include "Widget/SeedChooserScreen.h"
#include "Widget/GameButton.h"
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
#include <map>
#include <set>
#include <stdexcept>
#include <tuple>
#include <vector>

namespace
{
using Json = nlohmann::json;

// Adventure 3-1 uses only the first six. All Survival stages use ten.
constexpr std::array PoolDeck = {SEED_PEASHOOTER, SEED_SUNFLOWER, SEED_CHERRYBOMB,
	SEED_WALLNUT, SEED_LILYPAD, SEED_REPEATER,
	SEED_CATTAIL, SEED_GATLINGPEA, SEED_TALLNUT, SEED_JALAPENO};

// Stable ID order, independent of both the previous bank and the fixed fixture.
constexpr std::array Candidates = {SEED_CATTAIL, SEED_CHERRYBOMB, SEED_GATLINGPEA,
	SEED_JALAPENO, SEED_LILYPAD, SEED_MELONPULT, SEED_PEASHOOTER, SEED_PUMPKINSHELL,
	SEED_REPEATER, SEED_SNOWPEA, SEED_SUNFLOWER, SEED_TALLNUT, SEED_TORCHWOOD,
	SEED_TWINSUNFLOWER, SEED_WALLNUT, SEED_WINTERMELON};

bool Endless(const LawnApp& app)
{
	return app.mGameMode == GAMEMODE_SURVIVAL_ENDLESS_STAGE_3;
}

bool TwoFlags(const LawnApp& app)
{
	return app.mGameMode == GAMEMODE_SURVIVAL_HARD_STAGE_3 || Endless(app);
}

bool Survival(const LawnApp& app)
{
	return app.mGameMode == GAMEMODE_SURVIVAL_NORMAL_STAGE_3 || TwoFlags(app);
}

const char* ModeName(const LawnApp& app)
{
	if (Endless(app))
		return "pool_survival_endless";
	if (app.mGameMode == GAMEMODE_SURVIVAL_HARD_STAGE_3)
		return "pool_survival_hard";
	return Survival(app) ? "pool_survival_normal" : "adventure";
}

[[noreturn]] void Unsupported(const LawnApp& app, uint64_t tick, const char* kind, int type, int phase)
{
	throw std::runtime_error(std::string("Unsupported AI ") + kind + " mode=" + ModeName(app) +
		" type=" + std::to_string(type) + " phase=" + std::to_string(phase) + " tick=" + std::to_string(tick));
}

int DeckSize(const LawnApp& app)
{
	return Survival(app) ? static_cast<int>(PoolDeck.size()) : 6;
}

bool Repicking(const LawnApp& app)
{
	return Survival(app) && (app.mBoard->mNextSurvivalStageCounter > 0 || app.mGameScene == SCENE_LEVEL_INTRO);
}

// All supported boards are flat. Use the same native pitch for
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
	default: throw std::runtime_error("Unsupported AI tutorial state.");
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
	case SEED_POTATOMINE: return "potato_mine";
	case SEED_SNOWPEA: return "snow_pea";
	case SEED_CHOMPER: return "chomper";
	case SEED_REPEATER: return "repeater";
	case SEED_PUFFSHROOM: return "puff_shroom";
	case SEED_SUNSHROOM: return "sun_shroom";
	case SEED_FUMESHROOM: return "fume_shroom";
	case SEED_GRAVEBUSTER: return "grave_buster";
	case SEED_HYPNOSHROOM: return "hypno_shroom";
	case SEED_SCAREDYSHROOM: return "scaredy_shroom";
	case SEED_ICESHROOM: return "ice_shroom";
	case SEED_DOOMSHROOM: return "doom_shroom";
	case SEED_LILYPAD: return "lily_pad";
	case SEED_SQUASH: return "squash";
	case SEED_THREEPEATER: return "threepeater";
	case SEED_TANGLEKELP: return "tangle_kelp";
	case SEED_JALAPENO: return "jalapeno";
	case SEED_SPIKEWEED: return "spikeweed";
	case SEED_TORCHWOOD: return "torchwood";
	case SEED_TALLNUT: return "tall_nut";
	case SEED_SEASHROOM: return "sea_shroom";
	case SEED_PLANTERN: return "plantern";
	case SEED_CACTUS: return "cactus";
	case SEED_BLOVER: return "blover";
	case SEED_SPLITPEA: return "split_pea";
	case SEED_STARFRUIT: return "starfruit";
	case SEED_PUMPKINSHELL: return "pumpkin";
	case SEED_MAGNETSHROOM: return "magnet_shroom";
	case SEED_CABBAGEPULT: return "cabbage_pult";
	case SEED_FLOWERPOT: return "flower_pot";
	case SEED_KERNELPULT: return "kernel_pult";
	case SEED_INSTANT_COFFEE: return "coffee_bean";
	case SEED_GARLIC: return "garlic";
	case SEED_UMBRELLA: return "umbrella_leaf";
	case SEED_MARIGOLD: return "marigold";
	case SEED_MELONPULT: return "melon_pult";
	case SEED_GATLINGPEA: return "gatling_pea";
	case SEED_TWINSUNFLOWER: return "twin_sunflower";
	case SEED_GLOOMSHROOM: return "gloom_shroom";
	case SEED_CATTAIL: return "cattail";
	case SEED_WINTERMELON: return "winter_melon";
	case SEED_GOLD_MAGNET: return "gold_magnet";
	case SEED_SPIKEROCK: return "spikerock";
	case SEED_COBCANNON: return "cob_cannon";
	case SEED_IMITATER: return "imitater";
	default: throw std::runtime_error("Unsupported AI seed.");
	}
}

const auto& Catalog(bool full)
{
	static const std::vector<SeedType> legacy(Candidates.begin(), Candidates.end());
	static const auto all = [] {
		std::vector<SeedType> seeds;
		for (int i = SEED_PEASHOOTER; i <= SEED_IMITATER; ++i)
			seeds.push_back(static_cast<SeedType>(i));
		return seeds;
	}();
	return full ? all : legacy;
}

SeedType Effective(SeedType seed, SeedType imitates)
{
	return seed == SEED_IMITATER ? imitates : seed;
}

Json CopyName(SeedType seed, SeedType imitates)
{
	return seed == SEED_IMITATER ? Json(SeedName(imitates)) : Json(nullptr);
}

const char* NativeStatus(const Plant& p)
{
	if (p.mSquished)
		return "squished";
	switch (p.mState)
	{
	case STATE_NOTREADY:
		if (p.mSeedType == SEED_POTATOMINE)
			return "potato_arming";
		if (p.mSeedType == SEED_IMITATER)
			return "imitater_preparing";
		if (p.mShootingCounter > 0)
			return "shooting";
		if (p.mDoSpecialCountdown > 0)
			return "arming";
		return "notready";
	case STATE_READY: return "ready";
	case STATE_DOINGSPECIAL: return "doingspecial";
	case STATE_SQUASH_LOOK: return "squash_look";
	case STATE_SQUASH_PRE_LAUNCH: return "squash_pre_launch";
	case STATE_SQUASH_RISING: return "squash_rising";
	case STATE_SQUASH_FALLING: return "squash_falling";
	case STATE_SQUASH_DONE_FALLING: return "squash_done_falling";
	case STATE_GRAVEBUSTER_LANDING: return "gravebuster_landing";
	case STATE_GRAVEBUSTER_EATING: return "gravebuster_eating";
	case STATE_CHOMPER_BITING: return "chomper_biting";
	case STATE_CHOMPER_BITING_GOT_ONE: return "chomper_biting_got_one";
	case STATE_CHOMPER_BITING_MISSED: return "chomper_biting_missed";
	case STATE_CHOMPER_DIGESTING: return "chomper_digesting";
	case STATE_CHOMPER_SWALLOWING: return "chomper_swallowing";
	case STATE_POTATO_RISING: return "potato_rising";
	case STATE_POTATO_ARMED: return "potato_armed";
	case STATE_POTATO_MASHED: return "potato_mashed";
	case STATE_SPIKEWEED_ATTACKING: return "spikeweed_attacking";
	case STATE_SPIKEWEED_ATTACKING_2: return "spikeweed_attacking_2";
	case STATE_SCAREDYSHROOM_LOWERING: return "scaredyshroom_lowering";
	case STATE_SCAREDYSHROOM_SCARED: return "scaredyshroom_scared";
	case STATE_SCAREDYSHROOM_RAISING: return "scaredyshroom_raising";
	case STATE_SUNSHROOM_SMALL: return "sunshroom_small";
	case STATE_SUNSHROOM_GROWING: return "sunshroom_growing";
	case STATE_SUNSHROOM_BIG: return "sunshroom_big";
	case STATE_MAGNETSHROOM_SUCKING: return "magnetshroom_sucking";
	case STATE_MAGNETSHROOM_CHARGING: return "magnetshroom_charging";
	case STATE_BOWLING_UP: return "bowling_up";
	case STATE_BOWLING_DOWN: return "bowling_down";
	case STATE_CACTUS_LOW: return "cactus_low";
	case STATE_CACTUS_RISING: return "cactus_rising";
	case STATE_CACTUS_HIGH: return "cactus_high";
	case STATE_CACTUS_LOWERING: return "cactus_lowering";
	case STATE_TANGLEKELP_GRABBING: return "tanglekelp_grabbing";
	case STATE_COBCANNON_ARMING: return "cobcannon_arming";
	case STATE_COBCANNON_LOADING: return "cobcannon_loading";
	case STATE_COBCANNON_READY: return "cobcannon_ready";
	case STATE_COBCANNON_FIRING: return "cobcannon_firing";
	case STATE_KERNELPULT_BUTTER: return "kernelpult_butter";
	case STATE_UMBRELLA_TRIGGERED: return "umbrella_triggered";
	case STATE_UMBRELLA_REFLECTING: return "umbrella_reflecting";
	case STATE_IMITATER_MORPHING: return "imitater_morphing";
	case STATE_ZEN_GARDEN_WATERED: return "zen_garden_watered";
	case STATE_ZEN_GARDEN_NEEDY: return "zen_garden_needy";
	case STATE_ZEN_GARDEN_HAPPY: return "zen_garden_happy";
	case STATE_MARIGOLD_ENDING: return "marigold_ending";
	case STATE_FLOWERPOT_INVULNERABLE: return "flowerpot_invulnerable";
	case STATE_LILYPAD_INVULNERABLE: return "lilypad_invulnerable";
	default: throw std::runtime_error("Unknown plant state.");
	}
}

const char* PlantStatus(const Plant& plant)
{
	if (plant.mSquished)
		return "squished";
	switch (plant.mSeedType)
	{
	case SEED_LILYPAD: return plant.mState == STATE_LILYPAD_INVULNERABLE ? "invulnerable" : "idle";
	case SEED_TORCHWOOD: return "idle";
	case SEED_MELONPULT:
	case SEED_WINTERMELON:
	case SEED_SNOWPEA:
	case SEED_CATTAIL:
	case SEED_GATLINGPEA:
	case SEED_REPEATER:
	case SEED_PEASHOOTER: return plant.mShootingCounter > 0 ? "shooting" : "idle";
	case SEED_TWINSUNFLOWER:
	case SEED_SUNFLOWER: return plant.mEatenFlashCountdown > 0 ? "flashing" : "idle";
	case SEED_JALAPENO:
	case SEED_CHERRYBOMB: return "arming";
	case SEED_PUMPKINSHELL:
	case SEED_TALLNUT:
	case SEED_WALLNUT:
		if (plant.mPlantHealth < plant.mPlantMaxHealth / 3)
			return "heavily_cracked";
		return plant.mPlantHealth < plant.mPlantMaxHealth * 2 / 3 ? "cracked" : "idle";
	default: throw std::runtime_error("Unsupported AI plant.");
	}
}

const char* ZombieName(ZombieType type)
{
	switch (type)
	{
	case ZOMBIE_NORMAL: return "normal";
	case ZOMBIE_FLAG: return "flag";
	case ZOMBIE_TRAFFIC_CONE: return "conehead";
	case ZOMBIE_POLEVAULTER: return "pole_vaulter";
	case ZOMBIE_PAIL: return "buckethead";
	case ZOMBIE_NEWSPAPER: return "newspaper";
	case ZOMBIE_DOOR: return "screen_door";
	case ZOMBIE_FOOTBALL: return "football";
	case ZOMBIE_DANCER: return "dancer";
	case ZOMBIE_BACKUP_DANCER: return "backup_dancer";
	case ZOMBIE_DUCKY_TUBE: return "ducky_tube";
	case ZOMBIE_SNORKEL: return "snorkel";
	case ZOMBIE_ZAMBONI: return "zamboni";
	case ZOMBIE_BOBSLED: return "bobsled";
	case ZOMBIE_DOLPHIN_RIDER: return "dolphin_rider";
	case ZOMBIE_JACK_IN_THE_BOX: return "jack_in_the_box";
	case ZOMBIE_BALLOON: return "balloon";
	case ZOMBIE_DIGGER: return "digger";
	case ZOMBIE_POGO: return "pogo";
	case ZOMBIE_LADDER: return "ladder";
	case ZOMBIE_CATAPULT: return "catapult";
	case ZOMBIE_GARGANTUAR: return "gargantuar";
	case ZOMBIE_IMP: return "imp";
	case ZOMBIE_BUNGEE: return "bungee";
	case ZOMBIE_REDEYE_GARGANTUAR: return "redeye_gargantuar";
	default: throw std::runtime_error("Unsupported AI zombie.");
	}
}

CoinType LevelAward(const Board& board)
{
	if (Survival(*board.mApp))
		return COIN_TROPHY;
	return board.mLevel == 4 ? COIN_SHOVEL : COIN_FINAL_SEED_PACKET;
}

const char* ZombieState(const Zombie& zombie)
{
	if (zombie.mFromWave == Zombie::ZOMBIE_WAVE_WINNER)
		return "entering_house";
	switch (zombie.mZombiePhase)
	{
	case PHASE_ZOMBIE_NORMAL:
		if (zombie.mZombieType == ZOMBIE_ZAMBONI || zombie.mZombieType == ZOMBIE_CATAPULT)
			return "driving";
		if (!zombie.mHasHead)
			return "headless";
		return zombie.mIsEating ? "eating" : "walking";
	case PHASE_RISING_FROM_GRAVE: return "rising";
	case PHASE_ZOMBIE_DYING: return "dying";
	case PHASE_ZOMBIE_BURNED: return "burned";
	case PHASE_ZOMBIE_MOWERED: return "mowered";
	case PHASE_POLEVAULTER_PRE_VAULT: return "polevaulter_pre_vault";
	case PHASE_POLEVAULTER_IN_VAULT: return "polevaulter_in_vault";
	case PHASE_POLEVAULTER_POST_VAULT: return "polevaulter_post_vault";
	case PHASE_NEWSPAPER_READING: return "newspaper_reading";
	case PHASE_NEWSPAPER_MADDENING: return "newspaper_maddening";
	case PHASE_NEWSPAPER_MAD: return "newspaper_mad";
	case PHASE_DANCER_DANCING_IN: return "dancer_dancing_in";
	case PHASE_DANCER_SNAPPING_FINGERS: return "dancer_snapping_fingers";
	case PHASE_DANCER_SNAPPING_FINGERS_WITH_LIGHT: return "dancer_snapping_fingers_with_light";
	case PHASE_DANCER_SNAPPING_FINGERS_HOLD: return "dancer_snapping_fingers_hold";
	case PHASE_DANCER_DANCING_LEFT: return "dancer_dancing_left";
	case PHASE_DANCER_WALK_TO_RAISE: return "dancer_walk_to_raise";
	case PHASE_DANCER_RAISE_LEFT_1: return "dancer_raise_left_1";
	case PHASE_DANCER_RAISE_RIGHT_1: return "dancer_raise_right_1";
	case PHASE_DANCER_RAISE_LEFT_2: return "dancer_raise_left_2";
	case PHASE_DANCER_RAISE_RIGHT_2: return "dancer_raise_right_2";
	case PHASE_DANCER_RISING: return "dancer_rising";
	case PHASE_SNORKEL_WALKING: return "snorkel_walking";
	case PHASE_SNORKEL_INTO_POOL: return "snorkel_into_pool";
	case PHASE_SNORKEL_WALKING_IN_POOL: return "snorkel_walking_in_pool";
	case PHASE_SNORKEL_UP_TO_EAT: return "snorkel_up_to_eat";
	case PHASE_SNORKEL_EATING_IN_POOL: return "snorkel_eating_in_pool";
	case PHASE_SNORKEL_DOWN_FROM_EAT: return "snorkel_down_from_eat";
	case PHASE_JACK_IN_THE_BOX_RUNNING: return "jack_in_the_box_running";
	case PHASE_JACK_IN_THE_BOX_POPPING: return "jack_in_the_box_popping";
	case PHASE_BOBSLED_SLIDING: return "bobsled_sliding";
	case PHASE_BOBSLED_BOARDING: return "bobsled_boarding";
	case PHASE_BOBSLED_CRASHING: return "bobsled_crashing";
	case PHASE_POGO_BOUNCING: return "pogo_bouncing";
	case PHASE_POGO_HIGH_BOUNCE_1: return "pogo_high_bounce_1";
	case PHASE_POGO_HIGH_BOUNCE_2: return "pogo_high_bounce_2";
	case PHASE_POGO_HIGH_BOUNCE_3: return "pogo_high_bounce_3";
	case PHASE_POGO_HIGH_BOUNCE_4: return "pogo_high_bounce_4";
	case PHASE_POGO_HIGH_BOUNCE_5: return "pogo_high_bounce_5";
	case PHASE_POGO_HIGH_BOUNCE_6: return "pogo_high_bounce_6";
	case PHASE_POGO_FORWARD_BOUNCE_2: return "pogo_forward_bounce_2";
	case PHASE_POGO_FORWARD_BOUNCE_7: return "pogo_forward_bounce_7";
	case PHASE_DIGGER_TUNNELING: return "digger_tunneling";
	case PHASE_DIGGER_RISING: return "digger_rising";
	case PHASE_DIGGER_TUNNELING_PAUSE_WITHOUT_AXE: return "digger_tunneling_pause_without_axe";
	case PHASE_DIGGER_RISE_WITHOUT_AXE: return "digger_rise_without_axe";
	case PHASE_DIGGER_STUNNED: return "digger_stunned";
	case PHASE_DIGGER_WALKING: return "digger_walking";
	case PHASE_DIGGER_WALKING_WITHOUT_AXE: return "digger_walking_without_axe";
	case PHASE_DOLPHIN_WALKING: return "dolphin_walking";
	case PHASE_DOLPHIN_INTO_POOL: return "dolphin_into_pool";
	case PHASE_DOLPHIN_RIDING: return "dolphin_riding";
	case PHASE_DOLPHIN_IN_JUMP: return "dolphin_in_jump";
	case PHASE_DOLPHIN_WALKING_IN_POOL: return "dolphin_walking_in_pool";
	case PHASE_DOLPHIN_WALKING_WITHOUT_DOLPHIN: return "dolphin_walking_without_dolphin";
	case PHASE_CATAPULT_LAUNCHING: return "catapult_launching";
	case PHASE_CATAPULT_RELOADING: return "catapult_reloading";
	case PHASE_BUNGEE_DIVING: return "bungee_diving";
	case PHASE_BUNGEE_DIVING_SCREAMING: return "bungee_diving_screaming";
	case PHASE_BUNGEE_AT_BOTTOM: return "bungee_at_bottom";
	case PHASE_BUNGEE_GRABBING: return "bungee_grabbing";
	case PHASE_BUNGEE_RISING: return "bungee_rising";
	case PHASE_BUNGEE_HIT_OUCHY: return "bungee_hit_ouchy";
	case PHASE_GARGANTUAR_THROWING: return "gargantuar_throwing";
	case PHASE_GARGANTUAR_SMASHING: return "gargantuar_smashing";
	case PHASE_IMP_GETTING_THROWN: return "imp_getting_thrown";
	case PHASE_IMP_LANDING: return "imp_landing";
	case PHASE_BALLOON_FLYING: return "balloon_flying";
	case PHASE_BALLOON_POPPING: return "balloon_popping";
	case PHASE_BALLOON_WALKING: return "balloon_walking";
	case PHASE_LADDER_CARRYING: return "ladder_carrying";
	case PHASE_LADDER_PLACING: return "ladder_placing";
	default: throw std::runtime_error("Unsupported zombie phase.");
	}
}

// Mirror the position categories of Zombie::EffectedByDamage, not range,
// line of fire, invulnerability or eligibility of a particular attack.
const char* ZombieSpace(Zombie& zombie)
{
	if (zombie.mZombieType == ZOMBIE_BUNGEE && zombie.mZombiePhase != PHASE_BUNGEE_AT_BOTTOM &&
		zombie.mZombiePhase != PHASE_BUNGEE_GRABBING)
		return "off_ground";
	switch (zombie.mZombiePhase)
	{
	case PHASE_DIGGER_TUNNELING: return "underground";
	case PHASE_BALLOON_FLYING: return "air";
	case PHASE_POLEVAULTER_IN_VAULT:
	case PHASE_IMP_GETTING_THROWN:
	case PHASE_DIGGER_RISING:
	case PHASE_DIGGER_TUNNELING_PAUSE_WITHOUT_AXE:
	case PHASE_DIGGER_RISE_WITHOUT_AXE:
	case PHASE_DOLPHIN_INTO_POOL:
	case PHASE_DOLPHIN_IN_JUMP:
	case PHASE_SNORKEL_INTO_POOL:
	case PHASE_BALLOON_POPPING:
	case PHASE_RISING_FROM_GRAVE:
	case PHASE_BOBSLED_CRASHING:
	case PHASE_DANCER_RISING: return "off_ground";
	default:
		return zombie.mZombieType == ZOMBIE_SNORKEL && zombie.mInPool && !zombie.mIsEating ? "submerged" : "ground";
	}
}

}

Board& AIAdventure::EpisodeBoard(LawnApp& app) const
{
	const bool survival = Survival(app);
	if (!app.mBoard || app.mLoadingFailed || app.mShutdown || (!survival && app.mGameMode != GAMEMODE_ADVENTURE) ||
		!app.mDialogList.empty())
		throw std::runtime_error("Unexpected AI lifecycle transition.");

	auto& board = *app.mBoard;
	const bool lost = app.mBoardResult == BOARDRESULT_LOST && app.mGameScene == SCENE_ZOMBIES_WON;
	const bool repick = survival && app.mGameScene == SCENE_LEVEL_INTRO;
	// The native app result may still be WON from an earlier flag. The Board's
	// award latch resets in InitZombieWaves. A countdown can also start without loot.
	const bool awarded = board.mLevelAwardSpawned && !board.IsSurvivalStageWithRepick();
	if ((!lost && !repick && app.mGameScene != SCENE_PLAYING) ||
		(awarded && app.mBoardResult != BOARDRESULT_WON) ||
		(!survival && !lost && !awarded && app.mBoardResult != BOARDRESULT_NONE) ||
		((board.mBoardFadeOutCounter >= 0 || board.mLevelComplete) && !awarded))
		throw std::runtime_error("Inconsistent result or scene.");
	const bool fixture = survival ? (board.StageHasPool() && board.mLevel == 0 && board.mChallenge &&
		board.mChallenge->mSurvivalStage >= 0 && (Endless(app) || board.mChallenge->mSurvivalStage < 5)) :
		(app.IsFirstTimeAdventureMode() && (board.mLevel == 1 || board.mLevel == 4 || board.mLevel == 21));
	if (!fixture || board.mPaused || board.mTimeStopCounter || !board.mSeedBank || !board.mCursorObject ||
		!board.mAdvice || app.mEasyPlantingCheat)
		throw std::runtime_error("Board left the supported fixture.");
	TutorialName(board.mTutorialState);
	const auto& cursor = *board.mCursorObject;
	const bool targeting = !aiming.is_null() && cursor.mCursorType == CURSOR_TYPE_COBCANNON_TARGET;
	if ((!targeting && cursor.mCursorType != CURSOR_TYPE_NORMAL) || cursor.mType != SEED_NONE ||
		cursor.mSeedBankIndex != -1 || board.mTutorialState == TUTORIAL_LEVEL_1_PLANT_PEASHOOTER ||
		board.mTutorialState == TUTORIAL_MORESUN_PLANT_SUNFLOWER)
		throw std::runtime_error("Unfinished card pickup at an AI boundary.");

	if (board.mSeedBank->mNumPackets != (survival || board.mLevel == 21 ? DeckSize(app) : board.mLevel))
		throw std::runtime_error("Invalid seed bank.");
	for (int slot = 0; slot < board.mSeedBank->mNumPackets; ++slot)
	{
		const auto& packet = board.mSeedBank->mSeedPackets[slot];
		if (repick && packet.mPacketType == SEED_NONE && app.mSeedChooserScreen)
			continue;
		SeedName(packet.mPacketType);
		if (packet.mPacketType != (deck.empty() ? PoolDeck.at(slot) : deck.at(slot)) ||
			packet.mImitaterType != (packet.mPacketType == SEED_IMITATER ? imitates : SEED_NONE))
			throw std::runtime_error("Unexpected seed packet in the AI fixture.");
	}
	for (auto* shot : board.mProjectiles)
		if (!shot->mDead && !(full && shot->mProjectileType >= PROJECTILE_PEA &&
			shot->mProjectileType <= PROJECTILE_BUTTER) && shot->mProjectileType != PROJECTILE_PEA && !(survival &&
			(shot->mProjectileType == PROJECTILE_SPIKE || shot->mProjectileType == PROJECTILE_SNOWPEA ||
			shot->mProjectileType == PROJECTILE_MELON || shot->mProjectileType == PROJECTILE_WINTERMELON ||
			shot->mProjectileType == PROJECTILE_FIREBALL ||
			(TwoFlags(app) && shot->mProjectileType == PROJECTILE_BASKETBALL))))
			Unsupported(app, ticks, "projectile", shot->mProjectileType, shot->mMotionType);
	for (auto* zombie : board.mZombies)
	{
		if (zombie->mDead || !zombie->IsOnBoard())
			continue;
		try
		{
			ZombieName(zombie->mZombieType);
			ZombieState(*zombie);
		}
		catch (const std::runtime_error&)
		{
			Unsupported(app, ticks, "zombie", zombie->mZombieType, zombie->mZombiePhase);
		}
		if ((!survival && zombie->mZombieType > ZOMBIE_TRAFFIC_CONE) || (board.mLevel == 1 && zombie->mZombieType != ZOMBIE_NORMAL) ||
			!std::isfinite(zombie->mPosX) || !std::isfinite(zombie->mPosY))
			Unsupported(app, ticks, "zombie in fixture", zombie->mZombieType, zombie->mZombiePhase);
	}
	for (auto* item : board.mGridItems)
		if (!item->mDead && !(full && item->mGridItemType == GRIDITEM_CRATER) && !(survival && item->mGridItemType == GRIDITEM_LADDER))
			Unsupported(app, ticks, "grid item", item->mGridItemType, item->mGridItemState);
	for (auto* coin : board.mCoins)
		if (!coin->mDead && ((!coin->IsSun() && !(board.mLevel == 21 && coin->IsMoney()) &&
			!(survival && !coin->IsLevelAward()) && !(awarded && coin->mType == LevelAward(board))) ||
			!std::isfinite(coin->mPosX) || !std::isfinite(coin->mPosY)))
			Unsupported(app, ticks, "collectible", coin->mType, coin->mCoinMotion);
	for (auto* plant : board.mPlants)
	{
		if (plant->mDead)
			continue;
		if (full)
		{
			SeedName(plant->mSeedType);
			NativeStatus(*plant);
			continue;
		}
		if (std::find(Candidates.begin(), Candidates.end(), plant->mSeedType) == Candidates.end() ||
			(board.mLevel == 1 && plant->mSeedType != SEED_PEASHOOTER) ||
			plant->mImitaterType != SEED_NONE || (plant->mState != STATE_NOTREADY &&
			!(plant->mSeedType == SEED_LILYPAD && plant->mState == STATE_LILYPAD_INVULNERABLE)))
			Unsupported(app, ticks, "plant", plant->mSeedType, plant->mState);
	}
	return board;
}

namespace
{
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
	if (board.mCutScene->IsSurvivalRepick())
		return result;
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
		throw std::runtime_error("Missing level reward.");
	if (!award->mHitGround)
		return;
	if (!CanHit(*award))
		throw std::runtime_error("Level reward is unavailable.");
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

std::string PlantId(Board& board, const AIAdventure& game, Plant* plant)
{
	return game.episode + "-plant-" + std::to_string(board.mPlants.DataArrayGetID(plant));
}

const char* TypeLayer(const Plant& plant)
{
	const auto seed = Effective(plant.mSeedType, plant.mImitaterType);
	return Plant::IsFlying(seed) ? "overlay" : seed == SEED_PUMPKINSHELL ? "armor" :
		seed == SEED_LILYPAD || seed == SEED_FLOWERPOT ? "base" : "main";
}

struct DigTarget
{
	Plant* plant;
	int x, y;
	const char* layer;
};

bool ShovelAvailable(LawnApp& app, const AIAdventure& game)
{
	auto& board = *app.mBoard;
	return Survival(app) && game.State(app) == "playing" && app.mGameScene == SCENE_PLAYING &&
		board.mShowShovel && !board.mTimeStopCounter && !board.HasLevelAwardDropped() &&
		board.mCursorObject->mCursorType == CURSOR_TYPE_NORMAL && board.CanInteractWithBoardButtons();
}

// In Pool Survival the normal and shovel cursors take the same branch in
// MouseHitTestPlant. Skip ordinary coin picking without changing cursor state.
auto ShovelTargets(LawnApp& app, const AIAdventure& game)
{
	std::map<std::string, DigTarget> targets;
	auto& board = *app.mBoard;
	if (!ShovelAvailable(app, game))
		return targets;

	for (auto* plant : board.mPlants)
	{
		if (plant->mDead || plant->mSquished)
			continue;
		// SpecialPlantHitTest uses a 25..50 px ring around (+40,+40)
		// for a shell with a main plant. Stay inside the native 85 px row.
		const bool shell = plant->mSeedType == SEED_PUMPKINSHELL;
		// Coffee Bean has a separate hit circle above the sleeping plant.
		const int yOffset = Plant::IsFlying(plant->mSeedType) ? 10 : shell ? 70 : 40;
		const int x = plant->mX + 40, y = plant->mY + yOffset;
		HitResult hit;
		if (!board.MouseHitTestPlant(x, y, &hit) || board.ToolHitTestHelper(&hit) != plant)
			continue;
		const char* layer = TypeLayer(*plant);
		targets.emplace(PlantId(board, game, plant), DigTarget{plant, x, y, layer});
	}
	return targets;
}

// The native cannon is selectable through either occupied square. Use
// the centre of its left tile, and let the native near-click guard expire.
auto Cannons(LawnApp& app, const AIAdventure& game)
{
	std::map<std::string, Plant*> ready;
	auto& board = *app.mBoard;
	if (!game.full || game.State(app) != "playing" || !board.CanInteractWithBoardButtons() ||
		board.mCursorObject->mCursorType != CURSOR_TYPE_NORMAL || board.HasLevelAwardDropped())
		return ready;
	for (auto* p : board.mPlants)
	{
		if (p->mDead || p->mSeedType != SEED_COBCANNON || p->mState != STATE_COBCANNON_READY ||
			p->NotOnGround() || p->mOnBungeeState != NOT_ON_BUNGEE)
			continue;
		HitResult hit;
		if (board.MouseHitTestPlant(p->mX + 40, p->mY + 40, &hit) && hit.mObject == p)
			ready.emplace(PlantId(board, game, p), p);
	}
	return ready;
}

// Pure checks only. Both enumeration and commit use this path before any MouseDown.
const char* PlantRejection(Board& board, int slot, int row, int col)
{
	if (board.mCutScene->IsSurvivalRepick())
		return "stage_transition";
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
	const auto type = Effective(packet.mPacketType, packet.mImitaterType);
	if (board.CanPlantAt(col, row, type) != PLANTING_OK)
	{
		PlantsOnLawn layers;
		board.GetPlantsOnLawn(col, row, &layers);
		return layers.mNormalPlant || (layers.mUnderPlant && type == SEED_LILYPAD) ? "occupied" : "terrain";
	}
	return nullptr;
}
}

// The chooser owns the cooldown by seed identity until CloseSeedChooser
// installs the new bank. No reads here depend on the proposed slot index.
namespace
{
bool Available(LawnApp& app, SeedType seed)
{
	auto& chooser = *app.mSeedChooserScreen;
	return app.HasSeedType(seed) && !chooser.SeedNotAllowedToPick(seed) &&
		!chooser.SeedNotAllowedDuringTrial(seed) && (seed == SEED_IMITATER ?
			!chooser.mImitaterButton->mDisabled && chooser.mChosenSeeds[seed].mSeedState == SEED_PACKET_HIDDEN :
			chooser.mChosenSeeds[seed].mSeedState == SEED_IN_CHOOSER);
}

int Carried(LawnApp& app, SeedType seed, SeedType copy)
{
	const auto& card = app.mSeedChooserScreen->mChosenSeeds[seed];
	return card.mRefreshing ? std::max(1, Plant::GetRefreshTime(seed, copy) - card.mRefreshCounter + 1) : 0;
}
}

Json AIAdventure::Selection(LawnApp& app) const
{
	auto* chooser = app.mSeedChooserScreen.get();
	if (!chooser || !chooser->mMouseVisible || chooser->mChooseState != CHOOSE_NORMAL ||
		chooser->mSeedsInBank || chooser->mSeedsInFlight || !app.mBoard->mCutScene->mSeedChoosing)
		throw std::runtime_error("Survival chooser not ready.");
	Json candidates = Json::array(), previous = Json::array();
	for (auto seed : deck)
		previous.push_back(seed == SEED_IMITATER ? std::string("imitater:") + SeedName(imitates) : SeedName(seed));
	// Inspect a detached packet. The chooser carries the imitater counter by
	// packet identity but computes refresh time using the new target.
	auto describe = [&](SeedType seed, SeedType copy) -> Json {
		SeedPacket packet;
		packet.SetPacketType(seed, copy);
		const int carry = Carried(app, seed, copy);
		return {{"seed", SeedName(Effective(seed, copy))}, {"available", Available(app, Effective(seed, copy))},
			{"cost_sun", app.mBoard->GetCurrentPlantCost(seed, copy)},
			{"recharge_ticks", Plant::GetRefreshTime(seed, copy) + 1}, {"carried_ticks", carry},
			{"on_install_ticks", carry ? carry : packet.mRefreshing ? packet.mRefreshTime + 1 : 0}};
	};
	for (auto seed : Catalog(full))
	{
		if (seed != SEED_IMITATER)
			candidates.push_back(describe(seed, SEED_NONE));
		else
		{
			Json targets = Json::array();
			for (int i = 0; i < SEED_GATLINGPEA; ++i)
				targets.push_back(describe(seed, static_cast<SeedType>(i)));
			candidates.push_back({{"seed", "imitater"}, {"available", Available(app, seed)}, {"targets", targets}});
		}
	}
	// Only actors actually placed by CutScene::PlaceStreetZombies. Never
	// consult the wave table, allowed types or any subsequent stage here.
	Json preview = nullptr;
	if (TwoFlags(app) || full)
	{
		std::set<std::string> types;
		for (auto* zombie : app.mBoard->mZombies)
		{
			if (zombie->mFromWave != Zombie::ZOMBIE_WAVE_CUTSCENE || zombie->IsDeadOrDying())
				continue;
			try
			{
				types.emplace(ZombieName(zombie->mZombieType));
			}
			catch (const std::runtime_error&)
			{
				Unsupported(app, ticks, "preview", zombie->mZombieType, zombie->mZombiePhase);
			}
		}
		if (!types.empty())
			preview = types;
	}
	return {{"count", DeckSize(app)}, {"distinct", true}, {"ordered", true}, {"imitater", full},
		{"previous", previous}, {"candidates", candidates}, {"enemy_preview", preview}};
}

const char* AIAdventure::TrySelect(LawnApp& app, const Json& action)
{
	Sexy::MTAutoDisallowRand noRandom;
	EpisodeBoard(app);
	Selection(app); // Validate the native chooser boundary before collecting the proposal.
	const auto& cards = action["seeds"];
	if (cards.size() != PoolDeck.size())
		return "selection_count";
	std::vector<SeedType> next;
	const auto& catalog = Catalog(full);
	SeedType copy = SEED_NONE;
	for (const auto& card : cards)
	{
		auto it = std::find_if(catalog.begin(), catalog.end(),
			[&](auto seed) { return card["seed"] == SeedName(seed); });
		if (it == catalog.end() || (*it != SEED_IMITATER && !card["imitates"].is_null()))
			return "unsupported_seed";
		if (*it == SEED_IMITATER)
		{
			for (int i = 0; i < SEED_GATLINGPEA; ++i)
				if (card["imitates"] == SeedName(static_cast<SeedType>(i)))
					copy = static_cast<SeedType>(i);
			if (copy == SEED_NONE || !Available(app, copy))
				return "invalid_imitater_target";
		}
		if (!Available(app, *it))
			return "seed_unavailable";
		if (std::find(next.begin(), next.end(), *it) != next.end())
			return "duplicate_seed";
		next.push_back(*it);
	}
	// Match the native chooser's warnings before committing the bank.
	auto missing = [&](auto seed) { return copy != seed && std::find(next.begin(), next.end(), seed) == next.end(); };
	if (!action["accept_warnings"].get<bool>() && !app.mBoard->mCutScene->IsSurvivalRepick())
	{
		if (missing(SEED_SUNFLOWER) && missing(SEED_TWINSUNFLOWER) && missing(SEED_SUNSHROOM))
			return "sun_warning";
		if (missing(SEED_LILYPAD) && missing(SEED_SEASHROOM) && missing(SEED_TANGLEKELP))
			return "pool_warning";
	}
	if (!action["accept_warnings"].get<bool>() && TwoFlags(app) &&
		missing(SEED_CATTAIL) && missing(SEED_CACTUS) && missing(SEED_BLOVER) &&
		!app.mSeedChooserScreen->FlyProtectionCurrentlyPlanted() && app.mSeedChooserScreen->FlyersAreComming())
		return "flyer_warning";
	deck = std::move(next);
	imitates = copy;
	starting = true;
	return nullptr;
}

void AIAdventure::AdvancePoolIntro(LawnApp& app, AIAdventure* selection)
{
	auto& scene = *app.mBoard->mCutScene;
	if (scene.IsShowingCrazyDave() && app.mCrazyDaveMessageIndex != -1)
	{
		scene.KeyDown(KeyCode::KEYCODE_RETURN);
		return;
	}
	if (!scene.mSeedChoosing)
		return;

	if (!app.mSeedChooserScreen)
		throw std::runtime_error("Missing pool seed chooser.");
	auto& chooser = *app.mSeedChooserScreen;
	if (!chooser.mMouseVisible || chooser.mChooseState != CHOOSE_NORMAL ||
		app.mBoard->mSeedBank->mNumPackets != DeckSize(app))
		throw std::runtime_error("Unexpected pool seed chooser.");
	if (chooser.mSeedsInFlight)
		return;
	const auto expected = [&](int slot) { return selection ? selection->deck.at(slot) : PoolDeck.at(slot); };
	if (chooser.mSeedsInBank < DeckSize(app))
	{
		const auto seed = expected(chooser.mSeedsInBank);
		auto& card = chooser.mChosenSeeds[seed];
		if (!Available(app, seed))
			throw std::runtime_error("Pool fixture seed is unavailable.");
		// Same commit as ImitaterDialog::MouseDown after validating the target.
		if (seed == SEED_IMITATER)
		{
			card.mSeedState = SEED_IN_CHOOSER;
			card.mImitaterType = selection->imitates;
			card.mX = chooser.mImitaterButton->mX;
			card.mY = chooser.mImitaterButton->mY;
		}
		chooser.ClickedSeedInChooser(card);
		if (seed == SEED_IMITATER)
			chooser.UpdateImitaterButton();
		return;
	}
	for (int slot = 0; slot < chooser.mSeedsInBank; ++slot)
		if (chooser.FindSeedInBank(slot) != expected(slot))
			throw std::runtime_error("Pool deck order changed during selection.");
	chooser.mAcceptAIWarnings = selection != nullptr;
	chooser.OnStartButton();
	chooser.mAcceptAIWarnings = false;
	if (scene.mSeedChoosing)
		throw std::runtime_error("Native seed submission did not finish.");
	if (selection)
		for (const auto& warning : chooser.mAIWarnings)
			selection->events.push_back({{"type", "warning_accepted"}, {"key", warning}});
}

std::string AIAdventure::State(const LawnApp& app) const
{
	if (episode.empty())
		return "ready";
	if (IsTerminal())
		return finalObservation.at("phase").get<std::string>();
	if (app.mBoardResult == BOARDRESULT_LOST)
		return "lost";
	if (autonomous && app.mGameScene == SCENE_LEVEL_INTRO)
	{
		if (starting)
			return "starting";
		if (app.mBoard->mCutScene->mSeedChoosing)
			return "seed_selection";
	}
	if (Repicking(app))
		return "stage_transition";
	if (app.mBoard && app.mBoard->mLevelAwardSpawned && app.mBoardResult == BOARDRESULT_WON &&
		(!Survival(app) || app.mBoard->IsFinalSurvivalStage()))
		return app.mBoard->mLevelComplete ? "won" : "finishing";
	return "playing";
}

Json AIAdventure::LegalActions(LawnApp& app) const
{
	if (IsTerminal())
		return {{"episode_id", episode}, {"revision", revision}, {"actions", Json::array()}, {"selection", nullptr}};
	Sexy::MTAutoDisallowRand noRandom;
	auto& board = EpisodeBoard(app);
	const auto phase = State(app);
	if (phase == "seed_selection")
		return {{"episode_id", episode}, {"revision", revision}, {"actions", Json::array()}, {"selection", Selection(app)}};
	if (phase == "starting")
		return {{"episode_id", episode}, {"revision", revision}, {"actions", Json::array({{{"type", "wait"}}})}, {"selection", nullptr}};
	const auto before = InputState(board);
	Json actions = Json::array({{{"type", "wait"}}});
	for (int slot = 0; slot < board.mSeedBank->mNumPackets; ++slot)
		for (int row = 0; row < Rows(board); ++row)
			for (int col = 0; col < MAX_GRID_SIZE_X; ++col)
				if (!PlantRejection(board, slot, row, col))
					actions.push_back({{"type", "plant"}, {"slot", slot}, {"row", row}, {"col", col}});
	for (const auto& [id, coin] : CollectibleSuns(board, *this))
		actions.push_back({{"type", "collect_sun"}, {"id", id}});
	for (const auto& [id, cannon] : Cannons(app, *this))
		for (int row = 0; row < Rows(board); ++row)
			for (int col = 0; col < MAX_GRID_SIZE_X; ++col)
				actions.push_back({{"type", "fire_cob"}, {"target_id", id}, {"row", row}, {"col", col}});
	for (const auto& [id, target] : ShovelTargets(app, *this))
		actions.push_back({{"type", "shovel"}, {"target_id", id}});
	if (InputState(board) != before)
		throw std::runtime_error("Legal action query changed input or advice state.");
	return {{"episode_id", episode}, {"revision", revision}, {"actions", actions}, {"selection", nullptr}};
}

const char* AIAdventure::TryFire(LawnApp& app, const Json& action, int count)
{
	auto& board = EpisodeBoard(app);
	const auto ready = Cannons(app, *this);
	auto it = ready.find(action["target_id"].get<std::string>());
	if (it == ready.end())
		return "cannon_unavailable";
	if (count < MinCobTicks)
		return "aim_budget";
	auto* p = it->second;
	p->MouseDown(p->mX + 40, p->mY + 40, 1);
	if (board.mCursorObject->mCursorType != CURSOR_TYPE_COBCANNON_TARGET ||
		board.mPlants.DataArrayTryToGet(board.mCursorObject->mCobCannonPlantID) != p)
		throw std::runtime_error("Native cannon selection failed.");
	aiming = action;
	PVZ_OBSERVE("timing.cob", "aim", {"source", Research::Entity(p)}, {"action", action}, {"revision", revision});
	return nullptr;
}

void AIAdventure::UpdateAim(LawnApp& app, bool cancel)
{
	if (aiming.is_null())
		return;
	auto& board = *app.mBoard;
	const auto& cursor = *board.mCursorObject;
	auto* p = board.mPlants.DataArrayTryToGet(cursor.mCobCannonPlantID);
	if (cancel || cursor.mCursorType != CURSOR_TYPE_COBCANNON_TARGET || !p || p->mDead ||
		aiming["target_id"] != PlantId(board, *this, p) || p->mState != STATE_COBCANNON_READY ||
		p->NotOnGround() || p->mOnBungeeState != NOT_ON_BUNGEE)
	{
		board.ClearCursor();
		aiming["type"] = "cob_cancelled";
		PVZ_OBSERVE("timing.cob", "cancel", {"action", aiming});
	}
	else
	{
		const int row = aiming["row"], col = aiming["col"];
		const Geometry grid(board);
		const int x = board.GridToPixelX(col, row) + grid.width / 2;
		const int y = board.GridToPixelY(col, row) + grid.height / 2;
		if (board.mCobCannonCursorDelayCounter > 0 &&
			std::hypot(x - board.mCobCannonMouseX, y - board.mCobCannonMouseY) < 100)
			return;
		board.MouseDownCobcannonFire(x, y, 1);
		if (p->mState != STATE_COBCANNON_FIRING || cursor.mCursorType != CURSOR_TYPE_NORMAL)
			throw std::runtime_error("Native cannon did not fire.");
		aiming["type"] = "cob_fired";
		PVZ_OBSERVE("timing.cob", "accepted", {"source", Research::Entity(p)}, {"action", aiming},
			{"x", x}, {"y", y}, {"water", board.mPlantRow[row] == PLANTROW_POOL});
	}
	aiming["tick"] = ticks;
	events.push_back(aiming);
	aiming = nullptr;
}

const char* AIAdventure::TryPlant(LawnApp& app, int slot, int row, int col, Json& event) const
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
	const auto type = Effective(packet.mPacketType, packet.mImitaterType);
	const int x = board.GridToPixelX(col, row) + grid.width / 2;
	const int y = board.GridToPixelY(col, row) + grid.height / 2;
	if (board.PlantingPixelToGridX(x, y, type) != col ||
		board.PlantingPixelToGridY(x, y, type) != row || packet.mIndex != slot)
		throw std::runtime_error("Native planting target did not round trip.");

	// These directed handlers bypass coin hit testing. After pickup, any failure
	// invalidates the worker, even if the native handler simply returned early.
	const auto count = board.mPlants.mSize;
	const auto uses = packet.mTimesUsed;
	const int balance = board.mSunMoney;
	const int cost = board.GetCurrentPlantCost(packet.mPacketType, packet.mImitaterType);
	packet.MouseDown(0, 0, 1);
	if (app.mBoard != &board || !board.mCursorObject || packet.mActive ||
		board.mCursorObject->mCursorType != CURSOR_TYPE_PLANT_FROM_BANK ||
		board.mCursorObject->mSeedBankIndex != slot || board.GetSeedTypeInCursor() != type)
		throw std::runtime_error("Native seed pickup failed.");
	board.MouseDownWithPlant(x, y, 1);
	if (&EpisodeBoard(app) != &board)
		throw std::runtime_error("Board changed during planting.");
	PlantsOnLawn layers;
	board.GetPlantsOnLawn(col, row, &layers);
	Plant* placed = Plant::IsFlying(type) ? layers.mFlyingPlant :
		(type == SEED_LILYPAD || type == SEED_FLOWERPOT) ? layers.mUnderPlant :
		type == SEED_PUMPKINSHELL ? layers.mPumpkinPlant : layers.mNormalPlant;
	if (!placed || placed->mSeedType != packet.mPacketType ||
		board.mPlants.mSize != count + 1 || packet.mTimesUsed != uses + 1 || packet.mActive || !packet.mRefreshing)
		throw std::runtime_error("Native planting did not complete.");
	if (Endless(app) || full)
	{
		if (balance - board.mSunMoney != cost)
			throw std::runtime_error("Native price changed during planting.");
		event = {{"type", "planted"}, {"tick", ticks}, {"plant_id", PlantId(board, *this, placed)},
			{"seed", SeedName(placed->mSeedType)}, {"row", row}, {"col", col},
			{"cost_sun", cost}, {"sun_delta", board.mSunMoney - balance}};
		if (full)
			event["imitates"] = CopyName(packet.mPacketType, packet.mImitaterType);
	}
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

const char* AIAdventure::TryShovel(LawnApp& app, const std::string& id, Json& event) const
{
	auto& board = EpisodeBoard(app);
	DigTarget target;
	{
		Sexy::MTAutoDisallowRand noRandom;
		const auto before = InputState(board);
		const auto targets = ShovelTargets(app, *this);
		if (InputState(board) != before)
			throw std::runtime_error("Shovel validation changed input state.");
		const auto it = targets.find(id);
		if (it == targets.end())
			return "shovel_unavailable";
		target = it->second;
	}

	auto* plant = target.plant;
	const int row = plant->mRow, col = plant->mPlantCol;
	const int balance = board.mSunMoney;
	const auto counter = board.mPlantsShoveled;
	const bool ladder = board.GetLadderAt(col, row) != nullptr;
	const bool removeLadder = ladder && !Plant::IsFlying(plant->mSeedType);
	PlantsOnLawn layers;
	board.GetPlantsOnLawn(col, row, &layers);
	const bool restore = plant->mSeedType == SEED_CATTAIL && layers.mPumpkinPlant;
	const bool occupied = plant == layers.mUnderPlant || plant == layers.mNormalPlant || plant == layers.mPumpkinPlant || plant == layers.mFlyingPlant;
	board.PickUpTool(OBJECT_TYPE_SHOVEL);
	if (board.mCursorObject->mCursorType != CURSOR_TYPE_SHOVEL || board.ToolHitTest(target.x, target.y) != plant)
		throw std::runtime_error("Native shovel pickup or hit changed.");
	board.MouseDownWithTool(target.x, target.y, 1, CURSOR_TYPE_SHOVEL);
	if (&EpisodeBoard(app) != &board || !plant->mDead || board.mPlantsShoveled != counter + 1 ||
		board.mSunMoney != balance || (board.GetLadderAt(col, row) != nullptr) != (ladder && !removeLadder))
		throw std::runtime_error("Native shovel did not complete.");

	// Check the direct effect before any update can remove a different plant.
	PlantsOnLawn after;
	board.GetPlantsOnLawn(col, row, &after);
	auto remaining = [plant](Plant* p) { return p == plant ? nullptr : p; };
	if (after.mFlyingPlant != remaining(layers.mFlyingPlant) ||
		after.mNormalPlant != remaining(layers.mNormalPlant) ||
		after.mPumpkinPlant != remaining(layers.mPumpkinPlant) ||
		(restore ? (!after.mUnderPlant || after.mUnderPlant->mSeedType != SEED_LILYPAD) :
			after.mUnderPlant != remaining(layers.mUnderPlant)))
		throw std::runtime_error("Unexpected layer change during shovel.");
	event = {{"type", "shoveled"}, {"target_id", id}, {"seed", SeedName(plant->mSeedType)},
		{"row", row}, {"col", col}, {"layer", target.layer}, {"tick", ticks},
		{"survival_stage", board.mChallenge->mSurvivalStage}, {"sun_delta", board.mSunMoney - balance},
		{"ladder_removed", removeLadder}, {"restored_lily_pad_id", restore ? Json(PlantId(board, *this, after.mUnderPlant)) : Json(nullptr)}};
	if (Endless(app) || full)
		event["occupied_layer"] = occupied ? Json(target.layer) : Json(nullptr);
	return nullptr;
}

#if defined(PVZP_AI_HARD_TEST) || defined(PVZP_AI_ENDLESS_TEST)
namespace
{
// Isolated engineering binary. Exercise real movement, throws, ice and
// residue first, then position each stage at its two native flag waves.
void StageFixture(Board& board, int age)
{
	const bool first = board.mChallenge->mSurvivalStage == 0;
	if (first && age == 0)
	{
		board.mZombieCountDown = 3000;
#ifdef PVZP_AI_ENDLESS_TEST
		board.NewPlant(0, 0, SEED_TWINSUNFLOWER);
		board.NewPlant(1, 0, SEED_SUNFLOWER);
		board.NewPlant(3, 1, SEED_PUMPKINSHELL);
		board.NewPlant(2, 2, SEED_CATTAIL);
		board.NewPlant(2, 2, SEED_PUMPKINSHELL);
		board.NewPlant(5, 4, SEED_WINTERMELON)->Squish();
		// Set the crosshairs, not the grab state or target handles.
		auto aim = [&](int col, int row)
		{
			auto* z = board.AddZombieInRow(ZOMBIE_BUNGEE, row, 0);
			z->SetRow(row);
			z->mTargetCol = col;
			z->mPosX = z->mX = board.GridToPixelX(col, row);
			z->mPosY = z->GetPosYBasedOnRow(row);
			z->mY = static_cast<int>(z->mPosY);
			z->mAltitude = 1600;
		};
		aim(0, 0);
		aim(3, 1);
		aim(2, 2);
		board.AddZombieInRow(ZOMBIE_REDEYE_GARGANTUAR, 5, 0);
	}
	if (first && age == 1)
	{
		board.mSunMoney = 2000;
		for (auto* zombie : board.mZombies)
			if (zombie->mZombieType == ZOMBIE_REDEYE_GARGANTUAR)
				zombie->mBodyHealth = zombie->mBodyMaxHealth / 2 - 1;
		for (int i = 0; i < board.mSeedBank->mNumPackets; ++i)
		{
			auto& packet = board.mSeedBank->mSeedPackets[i];
			packet.mRefreshing = false;
			packet.mActive = true;
		}
#else
		board.NewPlant(0, 4, SEED_WALLNUT)->Squish();
		board.NewPlant(0, 4, SEED_TALLNUT);
		board.AddALadder(0, 4);
		board.NewPlant(7, 5, SEED_WALLNUT);
		// GetZombieRect reads the integer origin, normally synced on update.
		auto* digger = board.AddZombieInRow(ZOMBIE_DIGGER, 0, 0);
		digger->mPosX = digger->mX = 80;
		board.AddZombieInRow(ZOMBIE_BALLOON, 2, 0);
		auto* ice = board.AddZombieInRow(ZOMBIE_ZAMBONI, 5, 0);
		ice->mPosX = ice->mX = 650;
		auto* giant = board.AddZombieInRow(ZOMBIE_GARGANTUAR, 1, 0);
		giant->mBodyHealth = giant->mBodyMaxHealth / 2 - 1;
#endif
	}
	const int offset = age - (first ? 1600 : 20);
	if (offset == 0 || offset == 60 || offset == 120)
	{
		board.RemoveAllZombies();
		board.mCurrentWave = offset == 0 ? 9 : offset == 60 ? 10 : 19;
		board.mZombieCountDown = 1;
	}
	if (offset == 360)
		board.RemoveAllZombies(); // Last death triggers native award / repick.
}
}
#endif

const char* AIAdventure::Advance(LawnApp& app, int count)
{
	auto& board = EpisodeBoard(app);
	events = Json::array();
	const auto initial = State(app);
	const char* stop = "budget";
	for (int i = 0; i < count; ++i)
	{
		if (initial == "finishing")
			AcknowledgeAward(board);
#if defined(PVZP_AI_HARD_TEST) || defined(PVZP_AI_ENDLESS_TEST)
		if (TwoFlags(app) && initial == "playing")
			StageFixture(board, ++fixtureAge);
#endif
#ifdef PVZP_AI_FULL_TEST
		if (full && initial == "playing" && board.mChallenge->mSurvivalStage == 0)
		{
			++fixtureAge;
			if (fixtureAge == 1)
			{
				for (int i = 0; i < board.mSeedBank->mNumPackets; ++i)
				{
					auto& packet = board.mSeedBank->mSeedPackets[i];
					packet.mRefreshing = false;
					packet.mActive = true;
				}
			}
#ifdef PVZP_OBSERVER_TEST
			if (fixtureAge == 500)
			{
				board.NewPlant(0, 2, SEED_LILYPAD);
				board.NewPlant(0, 2, SEED_UMBRELLA);
				for (int i = 0; i < 2; ++i)
				{
					auto* catapult = board.AddZombieInRow(ZOMBIE_CATAPULT, 1, 0);
					catapult->mPosX = catapult->mX = 630;
				}
				board.NewPlant(7, 0, SEED_TALLNUT);
				board.NewPlant(7, 0, SEED_PUMPKINSHELL);
				auto* car = board.AddZombieInRow(ZOMBIE_ZAMBONI, 0, 0);
				car->mPosX = car->mX = 600;
			}
			if (fixtureAge == 1800)
			{
				auto* door = board.AddZombieInRow(ZOMBIE_DOOR, 4, 0);
				door->mPosX = door->mX = 550;
				door->mShieldHealth = 10;
				auto* paper = board.AddZombieInRow(ZOMBIE_NEWSPAPER, 5, 0);
				paper->mPosX = paper->mX = 550;
			}
#endif
			if (fixtureAge == 300)
			{
				auto* z = board.AddZombieInRow(ZOMBIE_NORMAL, 5, 0);
				// Let a planted, awakened Hypno-shroom be eaten normally.
				z->mPosX = z->mX = board.GridToPixelX(5, 5) - 10;
			}
			if (fixtureAge == 1100 && Endless(app))
			{
				auto* b = board.AddZombieInRow(ZOMBIE_BUNGEE, 1, 0);
				b->SetRow(1);
				b->mTargetCol = 0;
				b->mPosX = b->mX = board.GridToPixelX(0, 1);
				b->mPosY = b->GetPosYBasedOnRow(1);
				b->mY = static_cast<int>(b->mPosY);
				b->mAltitude = 1600;
			}
			if (fixtureAge == 5500 || fixtureAge == 5560 || fixtureAge == 5620)
			{
				board.RemoveAllZombies();
				board.mCurrentWave = fixtureAge == 5500 ? 9 : fixtureAge == 5560 ? 10 : 19;
				board.mZombieCountDown = 1;
			}
			if (fixtureAge == 5860)
				board.RemoveAllZombies();
		}
#endif
		UpdateAim(app, false);
		// One complete application update, including the native stage increment.
		Research::Tick(ticks + 1);
		app.UpdateAITick(i % 32 == 0);
		++ticks;
		if (!aiming.is_null() && (State(app) != "playing" || i + 1 == count))
			UpdateAim(app, true);
		if (&EpisodeBoard(app) != &board)
			throw std::runtime_error("Board changed during the AI step.");
		if (starting)
		{
			if (app.mGameScene == SCENE_PLAYING)
			{
				starting = false;
#if defined(PVZP_AI_HARD_TEST) || defined(PVZP_AI_ENDLESS_TEST)
				if (TwoFlags(app))
				{
					fixtureAge = 0;
					StageFixture(board, fixtureAge);
				}
#endif
#ifdef PVZP_AI_FULL_TEST
				// Isolated test binary. Seed upgrade bases and accelerate setup only.
				if (full && board.mChallenge->mSurvivalStage == 0)
				{
					board.mSunMoney = 9000;
					board.mZombieCountDown = 12000;
#ifndef PVZP_OBSERVER_TEST
					board.NewPlant(1, 0, SEED_KERNELPULT);
#endif
					board.NewPlant(0, 1, SEED_REPEATER);
					board.NewPlant(1, 1, SEED_SUNFLOWER);
					board.NewPlant(2, 1, SEED_FUMESHROOM);
					board.NewPlant(3, 1, SEED_SPIKEWEED);
					board.NewPlant(4, 1, SEED_MAGNETSHROOM);
					board.NewPlant(5, 1, SEED_MELONPULT);
					board.NewPlant(1, 2, SEED_LILYPAD);
#ifdef PVZP_OBSERVER_TEST
					board.NewPlant(0, 0, SEED_COBCANNON);
					board.NewPlant(0, 4, SEED_WINTERMELON);
					board.NewPlant(0, 5, SEED_WINTERMELON);
					for (int row : {4, 5})
					{
						auto* door = board.AddZombieInRow(ZOMBIE_DOOR, row, 0);
						door->mPosX = door->mX = 620;
					}
#endif
				}
#endif
#ifdef PVZP_AI_SHOVEL_TEST
				// Separate engineering build only. No request can create this layout.
				if (board.mChallenge->mSurvivalStage == 0)
				{
					board.NewPlant(0, 0, SEED_TALLNUT);
					board.AddALadder(0, 0);
					for (int col : {0, 1})
					{
						board.NewPlant(col, 2, SEED_LILYPAD);
						board.NewPlant(col, 2, SEED_PEASHOOTER);
						board.NewPlant(col, 2, SEED_PUMPKINSHELL);
					}
					board.NewPlant(0, 3, SEED_CATTAIL);
					board.NewPlant(0, 3, SEED_PUMPKINSHELL);
				}
#endif
			}
			else
				AdvancePoolIntro(app, this);
		}
		else if (!autonomous && board.mCutScene->IsSurvivalRepick())
			AdvancePoolIntro(app);
		const auto phase = State(app);
		if (phase == "lost" || phase == "won")
		{
			if (Survival(app) && phase == "won" &&
				(Endless(app) || !board.IsFinalSurvivalStage() || board.GetSurvivalFlagsCompleted() != (app.mGameMode == GAMEMODE_SURVIVAL_HARD_STAGE_3 ? 10 : 5)))
				throw std::runtime_error("Premature Survival settlement.");
			++revision;
			finalObservation = Observe(app);
			app.KillBoard();
			return "terminal";
		}
		if (phase != initial)
		{
			boundaryTicks = 0;
			stop = phase == "seed_selection" ? "seed_selection" :
				phase == "playing" ? "stage_started" : phase == "stage_transition" ? "stage_transition" : "finishing";
			break;
		}
		if (initial != "playing" && ++boundaryTicks >= 3000)
			throw std::runtime_error("Repick or settlement exceeded 3000 ticks.");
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
	const bool survival = Survival(app);
	const bool hard = TwoFlags(app) || full;
	const bool done = phase == "won" || phase == "lost";
	const auto plantId = [&](Plant* plant) -> Json
	{
		if (!plant)
			return nullptr;
		return PlantId(board, *this, plant);
	};
	Json plants = Json::array();
	for (auto* plant : board.mPlants)
	{
		if (plant->mDead)
			continue;
		plants.push_back({{"id", plantId(plant)}, {"type", SeedName(plant->mSeedType)}, {"imitates", CopyName(plant->mSeedType, plant->mImitaterType)},
			{"row", plant->mRow}, {"col", plant->mPlantCol}, {"hp", plant->mPlantHealth},
			{"state", full ? NativeStatus(*plant) : PlantStatus(*plant)}, {"asleep", plant->mIsAsleep}});
		if (full)
		{
			plants.back().update({{"imitated", plant->mImitaterType == SEED_IMITATER},
				{"width", plant->mSeedType == SEED_COBCANNON ? 2 : 1},
				{"state_ticks", plant->mStateCountdown}, {"special_ticks", plant->mDoSpecialCountdown},
				{"shooting_ticks", plant->mShootingCounter}, {"wake_ticks", plant->mWakeUpCounter}});
		}
		if (Endless(app) || full)
		{
			const auto status = plant->mOnBungeeState;
			const char* layer = TypeLayer(*plant);
			plants.back().update({{"type_layer", layer}, {"occupied_layer", plant->NotOnGround() ? Json(nullptr) : Json(layer)},
				{"bungee_state", status == RISING_WITH_BUNGEE ? "rising" : status == GETTING_GRABBED_BY_BUNGEE ? "grabbed" : "none"},
				{"working", !plant->NotOnGround() && !plant->mIsAsleep && status == NOT_ON_BUNGEE &&
					(!full || (plant->mWakeUpCounter == 0 && plant->mSeedType != SEED_IMITATER))}});
		}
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
		if (hard)
			zombies.back().update({{"facing", zombie->IsWalkingBackwards() ? "right" : "left"},
				{"space", ZombieSpace(*zombie)}, {"eating", zombie->mIsEating}, {"chilled", zombie->mChilledCounter > 0}});
		if (full)
			zombies.back().update({{"side", zombie->mMindControlled ? "friendly" : "hostile"},
				{"frozen", zombie->mIceTrapCounter > 0}, {"buttered", zombie->mButteredCounter > 0}});
		if (Endless(app) && zombie->mZombieType == ZOMBIE_BUNGEE)
		{
			// Never predict a layer from the crosshair. The native handle may
			// become stale if a shovel removes the plant during the animation.
			auto* held = board.mPlants.DataArrayTryToGet(static_cast<unsigned>(zombie->mTargetPlantID));
			zombies.back().update({{"target_col", zombie->mTargetCol}, {"altitude_px", zombie->mAltitude},
				{"target_plant_id", held && !held->mDead && held->mOnBungeeState != NOT_ON_BUNGEE ? plantId(held) : Json(nullptr)}});
		}
	}

	const int rows = Rows(board);
	Json terrain = Json::array(), occupancy = Json::array(), features = Json::array();
	for (int row = 0; row < rows; ++row)
	{
		Json terrainRow = Json::array(), occupancyRow = Json::array();
		if (hard && board.mIceTimer[row] > 0 && board.mIceMinX[row] < BOARD_ICE_START)
		{
			Json first = nullptr;
			for (int col = 0; col < MAX_GRID_SIZE_X; ++col)
				if (board.IsIceAt(col, row))
				{
					first = col;
					break;
				}
			features.push_back({{"type", "ice"}, {"row", row}, {"left_px", board.mIceMinX[row]},
				{"right_px", BOARD_ICE_START}, {"first_col", first}});
		}
		for (int col = 0; col < MAX_GRID_SIZE_X; ++col)
		{
			if (full && board.GetCraterAt(col, row))
				features.push_back({{"type", "crater"}, {"row", row}, {"col", col}});
			if (hard && board.GetLadderAt(col, row))
				features.push_back({{"type", "ladder"}, {"row", row}, {"col", col}});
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
		if (packet.mPacketType == SEED_NONE)
		{
			if (phase == "seed_selection")
				continue;
			const auto seed = autonomous ? deck.at(slot) : PoolDeck.at(slot);
			const auto copy = seed == SEED_IMITATER ? imitates : SEED_NONE;
			const int left = Carried(app, seed, copy);
			packets.push_back({{"slot", slot}, {"seed", SeedName(seed)}, {"imitates", CopyName(seed, copy)},
				{"cost_sun", board.GetCurrentPlantCost(seed, copy)}, {"cooldown_ticks", std::max(0, left)},
				{"active", false}});
			continue;
		}
		packets.push_back({{"slot", slot}, {"seed", SeedName(packet.mPacketType)},
			{"imitates", CopyName(packet.mPacketType, packet.mImitaterType)}, {"cost_sun", board.GetCurrentPlantCost(packet.mPacketType, packet.mImitaterType)},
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
			throw std::runtime_error("Unexpected mower in the AI fixture.");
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
	Json obs = {{"episode_id", episode}, {"revision", revision}, {"mode", ModeName(app)}, {"phase", phase}, {"tick", ticks},
		{"adventure_level", survival ? Json(nullptr) : Json(board.mLevel)},
		{"survival_stage", survival ? Json(board.mChallenge->mSurvivalStage) : Json(nullptr)},
		{"tutorial", TutorialName(board.mTutorialState)},
		{"board", {{"rows", rows}, {"cols", MAX_GRID_SIZE_X},
			{"geometry", {{"left_px", grid.left}, {"top_px", grid.top}, {"cell_width_px", grid.width},
				{"cell_height_px", grid.height}}}, {"terrain", terrain}, {"occupancy", occupancy}, {"features", features}}},
		{"sun", {{"balance", board.mSunMoney}, {"pending", board.CountSunBeingCollected()}}},
		{"plants", plants}, {"zombies", zombies}, {"seed_packets", packets}, {"collectible_sun", sun}, {"mowers", mowers},
		{"wave", {{"spawned", board.mCurrentWave}, {"total", board.mNumWaves}, {"flags_completed", survival ? Json(board.GetSurvivalFlagsCompleted()) : Json(nullptr)}}},
		{"terminal", {{"done", done}, {"outcome", done ? Json(phase) : Json(nullptr)}}}, {"seed_selection", nullptr}};
	if (TwoFlags(app))
	{
		obs["observation_version"] = Endless(app) ? "pool-endless-v1" : "pool-hard-v1";
		obs["wave"]["target_flags"] = Endless(app) ? Json(nullptr) : Json(10);
	}
	if (full)
		obs["plant_catalog"] = "full49-v1";
	if (survival)
		obs["shovel_available"] = ShovelAvailable(app, *this);
	if (autonomous)
	{
		obs["loadout_control"] = "agent";
		if (phase == "seed_selection")
			obs["seed_selection"] = Selection(app);
	}
	return obs;
}

#endif
