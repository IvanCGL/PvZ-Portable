#pragma once

#ifdef PVZP_AI_PROCESS

#include <cstdint>
#include <string>
#include <vector>
#include "ConstEnums.h"
#include <nlohmann/json.hpp>

class Board;
class LawnApp;

// The engine owns live state. Only the final snapshot outlives the Board.
struct AIAdventure
{
	std::string episode;
	uint64_t revision = 0;
	uint64_t ticks = 0;

	bool autonomous = false;
	bool full = false;
	static constexpr int MinCobTicks = 31;
	const char* TryFire(LawnApp& app, const nlohmann::json& action, int count);
	nlohmann::json events;
	static void AdvancePoolIntro(LawnApp& app, AIAdventure* selection = nullptr);
	const char* TrySelect(LawnApp& app, const nlohmann::json& action);
	bool CanCheckpoint(LawnApp& app) const;
	void SaveCheckpoint(LawnApp& app) const;
	void LoadCheckpoint(LawnApp& app, const std::string& branch);
	bool IsTerminal() const { return !finalObservation.is_null(); }
	std::string State(const LawnApp& app) const;
	nlohmann::json Observe(LawnApp& app) const;
	nlohmann::json LegalActions(LawnApp& app) const;
	// A non-null reason is always a rejection before pickup.
	const char* TryPlant(LawnApp& app, int slot, int row, int col, nlohmann::json& event) const;
	const char* TryCollectSun(LawnApp& app, const std::string& id) const;
	const char* TryShovel(LawnApp& app, const std::string& id, nlohmann::json& event) const;
	const char* Advance(LawnApp& app, int count);

private:
#if defined(PVZP_AI_FULL_TEST) || defined(PVZP_AI_HARD_TEST) || defined(PVZP_AI_ENDLESS_TEST)
	int fixtureAge = 0;
#endif
	Board& EpisodeBoard(LawnApp& app) const;
	std::vector<SeedType> deck;
	SeedType imitates = SEED_NONE;
	nlohmann::json aiming;
	void UpdateAim(LawnApp& app, bool cancel);
	bool starting = false;
	nlohmann::json Selection(LawnApp& app) const;
	int boundaryTicks = 0;
	nlohmann::json finalObservation;
};

#endif
