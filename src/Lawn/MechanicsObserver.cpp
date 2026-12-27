#ifdef PVZP_AI_PROCESS
#include "MechanicsObserver.h"
#include "Board.h"
#include "Plant.h"
#include "Projectile.h"
#include "Zombie.h"
#include "ProjectVersion.h"
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <unistd.h>

namespace Research
{
namespace
{
int file = -1;
bool opened = false;
std::string buffer, episode;
uint64_t tick = 0, seq = 0, lost = 0;
constexpr size_t Capacity = 1024 * 1024;
}

bool Active() noexcept { return file >= 0 && !episode.empty(); }
void Lost() noexcept { ++lost; }
void Tick(uint64_t value) noexcept { tick = value; }

void Record(const char* rule, const char* event, Json fields)
{
	fields.update({{"seq", ++seq}, {"episode", episode}, {"tick", tick}, {"rule", rule}, {"event", event}});
	auto line = fields.dump() + '\n';
	if (buffer.size() + line.size() > Capacity)
		++lost;
	else
		buffer += line;
}

void Flush() noexcept
{
	if (file < 0)
		return;
	size_t offset = 0;
	while (offset < buffer.size())
	{
		auto n = write(file, buffer.data() + offset, buffer.size() - offset);
		if (n <= 0)
		{
			std::fputs("Observer write failed. Incomplete evidence.\n", stderr);
			close(file);
			file = -1;
			break;
		}
		offset += n;
	}
	buffer.clear();
}

void Begin(const std::string& id, uint64_t start, bool restored) noexcept
{
	try
	{
		const char* path = std::getenv("PVZ_OBSERVER_FILE");
		const char* run = std::getenv("PVZ_OBSERVER_RUN");
		if (!path || !run)
			return;
		if (!opened)
		{
			opened = true;
			file = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
			if (file < 0)
				std::fputs("Observer unavailable. No evidence recorded.\n", stderr);
		}
		if (file < 0)
			return;
		tick = start;
		episode = id;
		Record("", "begin", {{"run", run}, {"pid", getpid()}, {"restored", restored},
			{"observer", "native-v1"}, {"build", PVZP_VERSION}, {"kb", "pool-mechanics-v1.1"}});
		Flush();
	}
	catch (...) { Lost(); }
}

void Pause() noexcept { episode.clear(); }

void End() noexcept
{
	if (file < 0)
		return;
	Flush();
	PVZ_OBSERVE("", "end", {"lost", lost});
	Flush();
	if (file >= 0)
		close(file);
	file = -1;
}

Json Entity(Plant* p)
{
	if (!p)
		return nullptr;
	return {{"plant", p->mBoard->mPlants.DataArrayGetID(p)}, {"type", p->mSeedType}, {"row", p->mRow},
		{"col", p->mPlantCol}, {"hp", p->mPlantHealth}, {"state", p->mState}, {"squished", p->mSquished},
		{"dead", p->mDead}, {"grab", p->mOnBungeeState}, {"special", p->mDoSpecialCountdown}};
}

Json Entity(Zombie* z)
{
	if (!z)
		return nullptr;
	return {{"zombie", z->mBoard->mZombies.DataArrayGetID(z)}, {"type", z->mZombieType}, {"row", z->mRow},
		{"x", z->mPosX}, {"vx", z->mVelX}, {"state", z->mZombiePhase}, {"body", z->mBodyHealth}, {"shield", z->mShieldHealth},
		{"helmet", z->mHelmHealth}, {"flying", z->mFlyingHealth}, {"chill", z->mChilledCounter},
		{"ice", z->mIceTrapCounter}, {"friendly", z->mMindControlled}, {"dead", z->mDead}};
}

unsigned Shot(Projectile* p) { return p->mBoard->mProjectiles.DataArrayGetID(p); }
}
#endif
