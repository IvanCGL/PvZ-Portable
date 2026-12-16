#pragma once

#ifdef PVZP_AI_PROCESS

#include <cstdint>
#include <string>
#include <nlohmann/json.hpp>

class LawnApp;

// The engine owns live state. Only the final snapshot outlives the Board.
struct AIAdventure
{
	std::string episode;
	uint64_t revision = 0;
	uint64_t ticks = 0;

	static void AdvancePoolIntro(LawnApp& app);
	bool IsTerminal() const { return !finalObservation.is_null(); }
	std::string State(const LawnApp& app) const;
	nlohmann::json Observe(LawnApp& app) const;
	nlohmann::json LegalActions(LawnApp& app) const;
	// A non-null reason is always a rejection before pickup.
	const char* TryPlant(LawnApp& app, int slot, int row, int col) const;
	const char* TryCollectSun(LawnApp& app, const std::string& id) const;
	const char* Advance(LawnApp& app, int count);

private:
	int boundaryTicks = 0;
	nlohmann::json finalObservation;
};

#endif
