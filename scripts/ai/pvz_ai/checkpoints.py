"""Trusted, local full49 bundles. Only the controller touches the persistent directory."""

from copy import deepcopy
from hashlib import sha256
import json
import logging
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
import time

from .agents import AgentError
from .protocol import ENDLESS, FULL_FIXTURE, FULL_VERSION
from .stage_plan import CONFIG, StageMemory, validate_update
from .transport import ProtocolError, finite_number, same_json, unique_object

FORMAT = "pool-repick-v1"
FILES = {"boundary.v4", "handoff.cbor", "controller.json"}
LOGS = Path(__file__).resolve().parents[3] / "logs"


class ValidationError(ProtocolError):
    """Local checkpoint evidence failed, independent of JSONL transport."""


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def parse_file(data, name):
    try:
        obj = json.loads(data, object_pairs_hook=unique_object, parse_constant=finite_number,
                         parse_float=finite_number)
    except (ValueError, ProtocolError, RecursionError) as error:
        raise ValidationError(f"Invalid checkpoint JSON in {name}") from error
    require(isinstance(obj, dict), f"Expected an object in {name}")
    return obj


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


def usable_memory(obs, cached, *, source_episode, same_episode=True):
    """Only confirmed intent can travel. Always rebuild the preview from the live chooser."""
    context = cached if isinstance(cached, dict) else {}
    live = StageMemory()
    live.observe(obs)
    issues = []
    prior = context.get("prior_plan")
    if prior is None:
        issues.append("plan_missing")
    elif not same_episode:
        issues.append("plan_episode_mismatch")
    elif not isinstance(prior, dict) or set(prior) != {"stage", "intent"}:
        issues.append("plan_invalid")
    # A confirmed wait can update intent after the stage advances but before selection opens.
    elif type(prior["stage"]) is not int or not 0 <= prior["stage"] <= obs["survival_stage"]:
        issues.append("plan_stage_invalid")
    else:
        try:
            validate_update(prior["intent"], True)
        except AgentError:
            issues.append("plan_invalid")
        else:
            live.plan, live.plan_stage = prior["intent"], prior["stage"]
    # A branch ID change alone is expected. Check the cache under its original ID.
    try:
        matches = same_json(context.get("seen_preview"), dict(live.preview, episode_id=source_episode))
    except (ValueError, TypeError, RecursionError):
        matches = False
    if not matches:
        issues.append("preview_rebuilt")
    return live.context(), issues


def install_memory(memory, context):
    prior = context["prior_plan"]
    memory.preview = deepcopy(context["seen_preview"])
    memory.episode = memory.preview["episode_id"]
    memory.plan = deepcopy(prior["intent"]) if prior else None
    memory.plan_stage = prior["stage"] if prior else None


def location(obs):
    return dict(episode_id=obs["episode_id"], stage=obs["survival_stage"],
                flags=obs["wave"]["flags_completed"], tick=obs["tick"], revision=obs["revision"])


def read_bundle(folder, compat, expected_id=None):
    """Check all files before starting a native load. Hashes detect corruption, not forgery."""
    require(not folder.is_symlink() and folder.is_dir()
            and all(not (folder / name).is_symlink() and (folder / name).is_file()
                    for name in FILES | {"manifest.json"}), "Incomplete checkpoint")
    raw = (folder / "manifest.json").read_bytes()
    key = digest(raw)
    require(key == (expected_id or folder.name), "Checkpoint ID mismatch")
    manifest = parse_file(raw, "manifest.json")
    require(canonical(manifest) == raw and manifest["format"] == FORMAT
            and same_json(manifest["compat"], compat), "Incompatible checkpoint")
    files = {name: (folder / name).read_bytes() for name in FILES}
    require(all(files.values()) and {k: digest(v) for k, v in files.items()} == manifest["sha256"],
            "Empty file or checkpoint checksum mismatch")
    controller = parse_file(files.pop("controller.json"), "controller.json")
    obs = controller.get("observation")
    require(isinstance(obs, dict), "Missing checkpoint observation")
    check_boundary(obs)
    require(same_json(location(obs), manifest["boundary"]), "Source boundary mismatch")
    # Keep an exact receipt of what the source stored, even when import will degrade.
    receipt = dict(id=key, manifest=manifest)
    if "memory" in controller:
        receipt["memory"] = controller["memory"]
    return receipt, obs, files


def save(root, env, compat, obs, memory, result, start_flags, parent, started, deadline):
    check_path(root, env.resources)
    check_boundary(obs)
    require(memory.pending is None and obs["episode_id"] == result.episode_id
            and result.steps == result.decisions, "Unconfirmed step or plan")
    require(same_json(obs, env.observe(deadline=deadline)) and not env.get_legal_actions(deadline=deadline),
            "Stale checkpoint boundary")
    context, issues = usable_memory(obs, memory.context(), source_episode=obs["episode_id"],
                                    same_episode=memory.episode == obs["episode_id"])
    files = dict(env.save_checkpoint(deadline=deadline))
    require(set(files) == FILES - {"controller.json"} and all(files.values()), "Incomplete native checkpoint")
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
        if issues:
            manifest["warnings"] = issues
        raw = canonical(manifest)
        (folder / "manifest.json").write_bytes(raw)
        receipt, _, _ = read_bundle(folder, compat, digest(raw))
        target = root / receipt["id"]
        if target.exists():
            raise FileExistsError("Checkpoint already published")
        if time.monotonic() >= deadline:
            raise TimeoutError("Checkpoint publication exceeded the episode budget")
        folder.rename(target)
    if issues:
        install_memory(memory, context)
    return receipt


def restore(folder, env, compat, memory, branch, deadline, *, import_log=None):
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
    context, issues = usable_memory(obs, receipt.get("memory"), source_episode=original["episode_id"])
    install_memory(memory, context)
    if import_log is not None:
        import_log.update(memory=context, warnings=issues)
    elif issues:
        logging.getLogger(__name__).warning("Checkpoint loaded with warnings: %s", ", ".join(issues))
    return obs, receipt
