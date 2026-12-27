#pragma once

#ifdef PVZP_AI_PROCESS
#include <nlohmann/json.hpp>

class Plant;
class Zombie;
class Projectile;

namespace Research
{
using Json = nlohmann::json;
void Begin(const std::string& episode, uint64_t tick, bool restored) noexcept;
void Pause() noexcept;
void End() noexcept;
void Flush() noexcept;
void Tick(uint64_t tick) noexcept;
bool Active() noexcept;
void Lost() noexcept;
void Record(const char* rule, const char* event, Json fields);
Json Entity(Plant*);
Json Entity(Zombie*);
unsigned Shot(Projectile*);

template<class F>
void Capture(F emit) noexcept
{
	if (!Active())
		return;
	try { emit(); }
	catch (...) { Lost(); }
}
}

// Only evaluate diagnostic expressions while recording. No calls back into gameplay.
#define PVZ_OBSERVE(rule, event, ...) Research::Capture([&] { Research::Record(rule, event, {__VA_ARGS__}); })
#else
#define PVZ_OBSERVE(...) ((void)0)
#endif
