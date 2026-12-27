"""Synchronous, single-owner environment. Deadlines use time.monotonic()."""

from copy import deepcopy
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from .protocol import (AGENT_FIXTURE, AGENT_FIXTURES, CANDIDATES, ENDLESS, HARD, MIN_COB_TICKS, TWO_FLAGS, POOL_DECK, SHOP_SEEDS,
                       SURVIVAL_MODES, SURVIVAL_DECK, SURVIVAL_FIXTURE, FULL_FIXTURE, FULL_SEEDS, FULL_VERSION,
                       check_hello, check_shovel_actions, check_step, check_types, fixture_for_level,
                       step_args, valid_action)
from .transport import Game, ProtocolError, require, same_json


class CommandError(Exception):
    """A structured refusal from the worker. Only nonfatal refusals are reusable."""

    def __init__(self, error):
        self.code = error["code"]
        self.fatal = error["fatal"]
        self.details = error["details"]
        super().__init__(f'{self.code}: {error["message"]}')


class Environment:
    engineering_fixture = None
    observer = None

    def __init__(self, executable, resources, *, level=None, mode="adventure", loadout="fixed", catalog="legacy16"):
        if catalog not in ("legacy16", "full49") or catalog == "full49" and loadout != "agent":
            raise ValueError("Full catalog requires agent selection")
        if loadout not in ("fixed", "agent") or loadout == "agent" and mode not in SURVIVAL_MODES:
            raise ValueError("Agent selection requires Pool Survival")
        if mode in TWO_FLAGS and loadout != "agent":
            raise ValueError("Pool Hard or Endless requires autonomous selection")
        if mode in SURVIVAL_MODES and level is None:
            self._fixture = dict(AGENT_FIXTURE if loadout == "agent" else SURVIVAL_FIXTURE, mode=mode)
            if catalog == "full49":
                self._fixture["fixture"] = FULL_FIXTURE
        elif mode == "adventure":
            self._fixture = fixture_for_level(1 if level is None else level)
        else:
            raise ValueError("Select Adventure with a level or Pool Survival without one")
        self.executable = Path(executable).resolve()
        self.resources = Path(resources).resolve()
        self._session = self._game = self._snapshot = None
        self._ids = count(1)

    @property
    def running(self):
        return self._game is not None

    @property
    def config(self):
        config = {"protocol": 1, "fixture": dict(self._fixture), "engine_seed": None}
        if self._fixture["mode"] in SURVIVAL_MODES:
            config["fixture_setup"] = dict(finished_adventure=1, fixed_deck=list(SURVIVAL_DECK),
                                           selection="fixture", slots=10, unlocked_seeds=49,
                                           purchases={**dict.fromkeys(SHOP_SEEDS, 1), "packet_upgrade": 4})
            if self._fixture in AGENT_FIXTURES:
                full = self._fixture["fixture"] == FULL_FIXTURE
                config["fixture_setup"].update(fixed_deck=None, selection="agent",
                                               plant_catalog=FULL_VERSION if full else "legacy16-v1",
                                               candidates=list(FULL_SEEDS if full else CANDIDATES))
            if self._fixture["mode"] == ENDLESS:
                config["fixture_setup"].update(target_flags=None, stages=None, waves_per_stage=20)
            elif self._fixture["mode"] == HARD:
                config["fixture_setup"].update(target_flags=10, stages=5, waves_per_stage=20)
        elif self._fixture["level"] == 21:
            config["fixture_setup"] = {"first_adventure": True, "fixed_deck": list(POOL_DECK),
                                       "purchases": [], "selection": "fixture"}
        return config

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, error_type, error, traceback):
        if error_type:
            self.abort()
        else:
            self.close()

    def start(self):
        if self.running:
            return self.hello()
        self._session = TemporaryDirectory(prefix="pvz-ai-")
        try:
            self._game = Game(self.executable, self.resources, Path(self._session.name), 10, self.observer)
            return self._request("hello", timeout=90)
        except BaseException:
            self.abort()
            raise

    def abort(self):
        """Reap without sending further commands, including on an ambiguous step."""
        try:
            if self.running:
                self._game.dispose()
        finally:
            self._game = self._snapshot = None
            if self._session is not None:
                self._session.cleanup()
                self._session = None

    def close(self):
        if self.running:
            try:
                result = self._request("close")
                require(result.get("closing") is True, "Close not acknowledged")
                self._game.expect_exit(0)
            finally:
                self.abort()

    def _request(self, command, args=None, *, timeout=5, deadline=None):
        if not self.running:
            raise RuntimeError("Start the environment first")
        expires = time.monotonic() + timeout
        if deadline is not None:
            expires = min(expires, deadline)
        request_id = f"p{next(self._ids)}"
        try:
            self._game.send(command, request_id, args=args, timeout=expires - time.monotonic())
            reply = self._game.receive(request_id, expires - time.monotonic())
            if not reply["ok"]:
                raise CommandError(reply["error"])
            result = reply["result"]
            try:
                self._validate(command, args, result)
            except (KeyError, IndexError, TypeError) as error:
                raise ProtocolError(f"Malformed {command} result: {error}") from error
            return result
        except CommandError as error:
            if error.fatal:
                self.abort()
            raise
        except BaseException:
            # The worker may already have executed the command. Never retry.
            self.abort()
            raise

    def _validate(self, command, args, result):
        old = self._snapshot
        if command == "hello":
            check_hello(result, old["phase"] if old else "ready")
            require(result.get("engineering_fixture") == self.engineering_fixture,
                    "Engineering fixture and game binary do not match")
            require(self._fixture["mode"] in result["modes"], "Worker lacks requested mode")
            if self._fixture in AGENT_FIXTURES:
                key = {HARD: "hard_fixtures", ENDLESS: "endless_fixtures"}.get(self._fixture["mode"], "survival_fixtures")
                require(self._fixture["fixture"] in result.get(key, [])
                        and "select_seeds" in result["step_actions"], "Worker lacks agent loadouts")
                if self._fixture["fixture"] == FULL_FIXTURE:
                    require(result.get("plant_catalogs", {}).get(FULL_FIXTURE) == FULL_VERSION
                            and result.get("fire_cob_min_ticks", MIN_COB_TICKS) == MIN_COB_TICKS
                            and "fire_cob" in result["step_actions"], "Worker lacks full catalog")
        elif command == "get_legal_actions":
            require(old is not None and result["episode_id"] == old["episode_id"]
                    and type(result["revision"]) is int and result["revision"] == old["revision"]
                    and same_json(result["selection"], old["seed_selection"]) and isinstance(result["actions"], list)
                    and bool(result["actions"]) != (old["terminal"]["done"] or old["phase"] == "seed_selection")
                    and (old["phase"] != "starting" or result["actions"] == [{"type": "wait"}])
                    and all(valid_action(a) for a in result["actions"]), "Invalid legal action response")
            check_shovel_actions(old, result["actions"])
        elif command in ("reset", "observe", "step", "save_checkpoint", "load_checkpoint"):
            obs = result["observation"]
            check_types(obs)
            expected = args if command == "reset" else self._fixture
            require((obs.get("plant_catalog") == FULL_VERSION) == (expected["fixture"] == FULL_FIXTURE),
                    "Catalog mismatch")
            require(obs["mode"] == expected["mode"] and obs["adventure_level"] == expected.get("level"),
                    "Unexpected fixture")
            require((obs.get("loadout_control") == "agent") == (expected in AGENT_FIXTURES), "Loadout mismatch")
            if command == "reset":
                require(result["seed"] is None and obs["revision"] == 0 and obs["phase"] == (
                        "seed_selection" if expected in AGENT_FIXTURES else "playing")
                        and (not old or old["episode_id"] != obs["episode_id"]), "Invalid reset")
                if expected["mode"] in SURVIVAL_MODES:
                    require(obs["survival_stage"] == 0 and obs["wave"]["spawned"] == 0
                            and not obs["plants"] and obs["sun"] == {"balance": 50, "pending": 0},
                            "Unexpected Survival reset")
                self._fixture = expected
            elif command == "load_checkpoint":
                require(old is None and obs["episode_id"] == "cp" + args["branch"]
                        and obs["phase"] == "seed_selection" and obs["survival_stage"] > 0,
                        "Invalid restored chooser")
            elif command in ("observe", "save_checkpoint"):
                require(same_json(obs, old), "Observation changed between steps")
            else:
                check_step(old, result, args["n_ticks"], args["action"])
            self._snapshot = deepcopy(obs)

    def hello(self):
        return self._request("hello")

    def reset(self, *, level=None, deadline=None):
        fixture = self._fixture if level is None else fixture_for_level(level)
        return self._request("reset", fixture, timeout=90, deadline=deadline)["observation"]

    def save_checkpoint(self, *, deadline=None):
        """Return the two native files from this private, frozen game session."""
        obs = self.observe(deadline=deadline)
        key = {k: obs[k] for k in ("episode_id", "revision")}
        root = Path(self._session.name)
        self._request("save_checkpoint", key, deadline=deadline)
        return {name: (root / name).read_bytes() for name in ("boundary.v4", "handoff.cbor")}

    def load_checkpoint(self, files, branch, *, deadline=None):
        """Install verified copies in a fresh worker, never a persistent path."""
        if self._snapshot is not None or not self.running:
            raise RuntimeError("Start a fresh worker before restoring")
        for name in ("boundary.v4", "handoff.cbor"):
            with (Path(self._session.name) / name).open("xb") as stream:
                stream.write(files[name])
        return self._request("load_checkpoint", {"branch": branch}, deadline=deadline)["observation"]

    def observe(self, *, deadline=None):
        return self._request("observe", deadline=deadline)["observation"]

    def get_legal_actions(self, *, deadline=None):
        return self._request("get_legal_actions", deadline=deadline)["actions"]

    def step(self, action, n_ticks, *, deadline=None):
        if self._snapshot is None:
            raise RuntimeError("Reset the environment first")
        if type(n_ticks) is not int or not 1 <= n_ticks <= 1000 or not valid_action(action):
            raise ValueError("Invalid action shape or tick count")
        args = step_args(self._snapshot, action, n_ticks)
        return self._request("step", args, timeout=90, deadline=deadline)
