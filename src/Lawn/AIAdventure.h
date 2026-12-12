#pragma once

#ifdef PVZP_AI_PROCESS

#include <cstdint>
#include <string>
#include <nlohmann/json_fwd.hpp>

class LawnApp;

// Process-local identity and counters. Only the engine owns gameplay state.
struct AIAdventure
{
	std::string episode;
	uint64_t revision = 0;
	uint64_t ticks = 0;

	nlohmann::json Observe(LawnApp& app) const;
	nlohmann::json LegalActions(LawnApp& app) const;
	// A non-null reason is always a rejection before pickup.
	const char* TryPlant(LawnApp& app, int slot, int row, int col) const;
	void Advance(LawnApp& app, int count);
};

#endif
