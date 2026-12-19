"""Trusted, local full49 bundles. Only the controller touches the persistent directory."""

from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
import time

from .protocol import ENDLESS, FULL_FIXTURE, FULL_VERSION
from .stage_plan import CONFIG, StageMemory, validate_update
from .transport import require, same_json

FORMAT = "pool-repick-v1"
FILES = {"boundary.v4", "handoff.cbor", "controller.json"}
LOGS = Path(__file__).resolve().parents[3] / "logs"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def digest(data):
    return sha256(data).hexdigest()


def remap(value, old, new):
    """Only apply to engine data. Never substitute arbitrary text in a plan."""
    if isinstance(value, dict):
        return {key: remap(item, old, new) for key, item in value.items()}
    if isinstance(value, list):
        return [remap(item, old, new) for item in value]
    if isinstance(value, str) and (value == old or value.startswith(old + "-")):
        return new + value[len(old):]
    return value


def check_path(path, resources):
    # The existing CLI isolation profile denies all access inside the checkout.
    resolved = Path(path).resolve()
    if (LOGS not in resolved.parents or LOGS.is_symlink() or Path(path).is_symlink()
            or resolved == resources or resources in resolved.parents):
        raise ValueError("Choose a private checkpoint directory below project logs/")


def compatibility(env, hello):
    fixture = env.config["fixture"]
    require(fixture == dict(mode=ENDLESS, fixture=FULL_FIXTURE)
            and hello.get("checkpoint_format") == FORMAT
            and {"save_checkpoint", "load_checkpoint"} <= set(hello["capabilities"]),
            "Worker lacks full49 Endless checkpoint support")
    return dict(engine_version=hello["engine_version"], engine_build=hello["engine_build"],
                binary_sha256=digest(env.executable.read_bytes()), platform=sys.platform,
                machine=platform.machine(), engineering_fixture=hello.get("engineering_fixture"),
                protocol=env.config["protocol"], fixture=fixture, catalog=FULL_VERSION, stage_planning=CONFIG)


def check_boundary(obs):
    require(obs["mode"] == ENDLESS and obs["plant_catalog"] == FULL_VERSION
            and obs["loadout_control"] == "agent" and obs["phase"] == "seed_selection"
            and not obs["terminal"]["done"] and obs["wave"]["spawned"] == 0
            and obs["wave"]["flags_completed"] == 2 * obs["survival_stage"] > 0,
            "Not an unsubmitted Endless repick")


def check_memory(obs, context):
    expected = StageMemory()
    expected.observe(obs)
    prior = context["prior_plan"]
    if prior is not None:
        validate_update(prior["intent"], True)
        # Board::InitSurvivalStage advances the stage during the transition.
        # A confirmed wait can therefore update intent before the chooser opens.
        require(type(prior["stage"]) is int and 0 <= prior["stage"] <= obs["survival_stage"],
                "Invalid committed plan stage")
        expected.plan, expected.plan_stage = prior["intent"], prior["stage"]
    require(same_json(context, expected.context()), "Chooser preview or plan provenance changed")


def location(obs):
    return dict(episode_id=obs["episode_id"], stage=obs["survival_stage"],
                flags=obs["wave"]["flags_completed"], tick=obs["tick"], revision=obs["revision"])


def read_bundle(folder, compat, expected_id=None):
    """Check all files before starting a native load. Hashes detect corruption, not forgery."""
    require(not folder.is_symlink() and {p.name for p in folder.iterdir()} == FILES | {"manifest.json"}
            and all(not p.is_symlink() and p.is_file() for p in folder.iterdir()), "Incomplete checkpoint")
    raw = (folder / "manifest.json").read_bytes()
    key = digest(raw)
    require(key == (expected_id or folder.name), "Checkpoint ID mismatch")
    manifest = json.loads(raw)
    require(canonical(manifest) == raw and manifest["format"] == FORMAT
            and same_json(manifest["compat"], compat), "Incompatible checkpoint")
    files = {name: (folder / name).read_bytes() for name in FILES}
    require({k: digest(v) for k, v in files.items()} == manifest["sha256"], "Checkpoint checksum mismatch")
    controller = json.loads(files.pop("controller.json"))
    obs, memory = controller["observation"], controller["memory"]
    check_boundary(obs)
    check_memory(obs, memory)
    require(same_json(location(obs), manifest["boundary"]), "Source boundary mismatch")
    return dict(id=key, manifest=manifest, memory=memory), obs, files


def save(root, env, compat, obs, memory, result, start_flags, parent, started, deadline):
    check_path(root, env.resources)
    check_boundary(obs)
    require(memory.pending is None and memory.episode == obs["episode_id"] == result.episode_id
            and result.steps == result.decisions, "Unconfirmed step or plan")
    context = memory.context()
    check_memory(obs, context)
    require(same_json(obs, env.observe(deadline=deadline)) and not env.get_legal_actions(deadline=deadline),
            "Stale checkpoint boundary")
    files = env.save_checkpoint(deadline=deadline)
    files["controller.json"] = canonical(dict(observation=obs, memory=context))
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root, prefix=".pending-") as tmp:
        folder = Path(tmp)
        for name, data in files.items():
            (folder / name).write_bytes(data)
        history = [] if parent is None else parent["manifest"]["history"] + [
            dict(id=parent["id"], run_id=parent["manifest"]["run_id"], spent=parent["manifest"]["spent"])]
        spent = dict(model_calls=result.model_calls, decisions=result.decisions, steps=result.steps,
                     ticks=result.ticks, elapsed_s=time.monotonic()-started, token_usage=dict(result.token_usage))
        manifest = dict(format=FORMAT, compat=compat, run_id=result.run_id, start_flags=start_flags,
                        boundary=location(obs), history=history, spent=spent,
                        sha256={name: digest(data) for name, data in files.items()})
        raw = canonical(manifest)
        (folder / "manifest.json").write_bytes(raw)
        receipt, _, _ = read_bundle(folder, compat, digest(raw))
        target = root / receipt["id"]
        if target.exists():
            raise FileExistsError("Checkpoint already published")
        if time.monotonic() >= deadline:
            raise TimeoutError("Checkpoint publication exceeded the episode budget")
        folder.rename(target)
    return receipt


def restore(folder, env, compat, memory, branch, deadline):
    check_path(folder, env.resources)
    receipt, original, files = read_bundle(folder, compat)
    require(memory.pending is None and memory.episode is None and branch != receipt["manifest"]["run_id"],
            "Restore requires fresh controller state")
    obs = env.load_checkpoint(files, branch, deadline=deadline)
    check_boundary(obs)
    expected = remap(original, original["episode_id"], "cp" + branch)
    require(same_json(obs, expected) and same_json(obs, env.observe(deadline=deadline))
            and not env.get_legal_actions(deadline=deadline), "Restored state differs from the saved chooser")
    # Bind the controller-available preview to the new instance. No model has
    # been called for this stage, and the last confirmed intent may be empty.
    memory.observe(obs)
    prior = receipt["memory"]["prior_plan"]
    if prior:
        memory.plan, memory.plan_stage = prior["intent"], prior["stage"]
    check_memory(obs, memory.context())
    return obs, receipt
