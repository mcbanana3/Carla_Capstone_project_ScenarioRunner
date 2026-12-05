"""Build pilot coverage reports and metric overlays from saved chase recordings."""

import argparse
import json
import math
from pathlib import Path
import sys

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))
from src.coverage.lead_brake import (CoverageTracker, DEFINITION, declared_input_count,
                                     definition_hash, forward_closing_mps)
from src.coverage.corpus import build_pilot_corpus
from src.execution.lifecycle import Termination
from src.oracle.geometry import surface_gap_m
from src.oracle.multi_actor import assess_interactions
from src.provenance.hashing import sha256_file


def panel(image, x, y, width, title, lines):
    import cv2
    bottom = y + 27 + 21 * len(lines)
    roi = image[y:bottom, x:x + width]
    if not roi.size:
        return
    roi[:] = (roi * 0.22 + 12).astype("uint8")
    cv2.rectangle(image, (x, y), (x + width, bottom), (135, 202, 101), 1)
    cv2.putText(image, title, (x + 10, y + 20), cv2.FONT_HERSHEY_SIMPLEX,
                0.49, (166, 236, 138), 1, cv2.LINE_AA)
    for index, line in enumerate(lines):
        cv2.putText(image, line, (x + 10, y + 42 + 21 * index), cv2.FONT_HERSHEY_SIMPLEX,
                    0.47, (247, 249, 252), 1, cv2.LINE_AA)


def render(source, output, capture_meta, bundle, result, variant):
    import cv2

    width, height = capture_meta["resolution"]
    if width < 920 or height < 440:
        raise ValueError("the overlay requires at least a 920 x 440 chase recording")
    rows = {row["world_frame"]: row for row in bundle["frames"]}
    trigger = bundle["trigger"]["trigger_tick"]
    trigger_frame = bundle["trigger"]["world_frame"]
    dt = bundle["fixed_delta_seconds"]
    frame_ids = capture_meta["world_frame_ids"]
    if len(frame_ids) != capture_meta["frame_count"] or any(
        right <= left for left, right in zip(frame_ids, frame_ids[1:])
    ):
        raise ValueError("video frame index is incomplete or out of order")
    target = cv2.VideoCapture(str(source))
    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"),
                             capture_meta["fps"], (width, height))
    matched = 0
    try:
        if not target.isOpened() or not writer.isOpened():
            raise RuntimeError("could not open the chase MP4 reader or writer")
        for frame_id in frame_ids:
            ok, image = target.read()
            if not ok:
                raise ValueError("video ended before the saved frame index")
            row = rows.get(frame_id)
            if row is None:
                metrics = ["Settling / outside measurement", "Per-frame metrics unavailable"]
                response = [f"Lead brake scheduled at {trigger * dt:.2f} s"]
            else:
                matched += 1
                tick = row["relative_tick"]
                ego, lead = (row["actors"][role] for role in ("ego", "lead_0"))
                gap = surface_gap_m(ego["box_vertices_m"], lead["box_vertices_m"])
                yaw = math.radians(ego["rotation_deg"]["yaw"])
                closing = forward_closing_mps(ego, lead, (math.cos(yaw), math.sin(yaw)))
                gap_label = f"{gap:.2f} m" if gap is not None else "N/A"
                metrics = [
                    f"Ego {math.hypot(*ego['velocity_mps']):.2f} m/s",
                    f"Lead {math.hypot(*lead['velocity_mps']):.2f} m/s",
                    f"Surface gap {gap_label}",
                    f"Closing speed {closing:+.2f} m/s",
                ]
                response = [
                    f"Measurement {tick * dt:.2f} s | tick {tick}",
                    f"Ego brake {ego['applied_control']['brake']:.2f}",
                    f"Lead brake {lead['applied_control']['brake']:.2f}",
                    ("Lead trigger next step" if frame_id == trigger_frame
                     else "After lead trigger" if tick > trigger else "Before lead trigger"),
                ]
            panel(image, 14, 14, 300, f"TOWN01 | LEAD BRAKING | {variant.upper()}",
                  [f"World frame {frame_id}", *response])
            panel(image, width - 251, 14, 237, "MEASURED VEHICLE STATE", metrics)
            observations = result["pilot_observations"]
            progress = result.get("preview_progress")
            summary = [
                f"Minimum gap {observations['behavior']['minimum_gap_m']:.2f} m",
                f"Input pairs {len(observations['input_cells'])} / {declared_input_count()} declared",
                f"Observed collision episodes {result['observed_collision_episodes']}",
                f"Evidence {result['evidence_status']}",
            ]
            if progress is not None:
                summary.extend([
                    f"New preview pairs +{progress['new_input_pairs']} | cumulative {progress['input_after']}",
                    f"Preview behavior cells {progress['behavior_after']} | accepted pairs {result['input_after']}",
                ])
            panel(image, 14, height - 43 - 21 * len(summary), 352, "RUN SUMMARY | PHASE 10 PILOT", summary)
            panel(image, width - 350, height - 105, 336, "VEHICLE ROLES AND CONTROLLER", [
                "EGO: nearest car | BasicAgent follows",
                "LEAD: car ahead | scripted braking",
                "ScenarioRunner: advances simulation",
            ])
            writer.write(image)
        if target.read()[0]:
            raise ValueError("video contains frames without a saved frame index")
        return matched
    finally:
        target.release()
        writer.release()


def annotate_run(directory, output, video, bundle, observations, variant, *, coverage=None):
    """Write a metrics video for a single run, using its own camera frame index."""
    if coverage is None:
        coverage = CoverageTracker().observe(bundle, observations)
    metrics = {**coverage, "evidence_status": observations["evidence_status"],
               "observed_collision_episodes": len(observations["collision_episodes"])}
    source = directory / video["file"]
    source_hash = sha256_file(source)
    if "sha256" in video and source_hash != video["sha256"]:
        raise ValueError(f"source video hash changed: {source}")
    matched = render(source, output, video, bundle, metrics, variant)
    if not matched:
        raise ValueError("no camera frames match the measurement snapshots")
    return {
        "file": output.name,
        "matched_measurement_frames": matched,
        "measurement_snapshots": len(bundle["frames"]),
        "source_sha256": source_hash,
        "sha256": sha256_file(output),
    }


def join_clips(paths, output):
    import cv2
    import math

    writer = None
    frame_count = 0
    try:
        for path in paths:
            reader = cv2.VideoCapture(str(path))
            try:
                if not reader.isOpened():
                    raise RuntimeError(f"could not open {path}")
                size = (int(reader.get(cv2.CAP_PROP_FRAME_WIDTH)),
                        int(reader.get(cv2.CAP_PROP_FRAME_HEIGHT)))
                fps = reader.get(cv2.CAP_PROP_FPS)
                if writer is None:
                    expected_size, expected_fps = size, fps
                    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
                    if not writer.isOpened():
                        raise RuntimeError("could not open the combined video writer")
                elif size != expected_size or not math.isclose(fps, expected_fps):
                    raise ValueError("combined clips must share resolution and frame rate")
                while True:
                    ok, frame = reader.read()
                    if not ok:
                        break
                    writer.write(frame)
                    frame_count += 1
            finally:
                reader.release()
    finally:
        if writer is not None:
            writer.release()
    return frame_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--skip-video", action="store_true", help="Build numeric reports and case catalog only")
    parser.add_argument("--combined-video", action="store_true",
                        help="Join the annotated runs into a single coverage demonstration")
    args = parser.parse_args()
    if args.combined_video and args.skip_video:
        parser.error("--combined-video requires video rendering")
    args.output.mkdir(parents=True, exist_ok=False)
    tracker = CoverageTracker()
    results = []
    case_inputs = []
    preview_input, preview_behavior = set(), set()
    for directory in args.runs:
        evidence_path = directory / "interaction_evidence.json"
        report = json.loads((directory / "lead_brake_report.json").read_text())
        if report["status"] != "ENGINEERING_RUN_COMPLETE" or sha256_file(evidence_path) != report["evidence_sha256"]:
            raise ValueError(f"run is incomplete or evidence hash changed: {directory}")
        bundle = json.loads(evidence_path.read_text())
        observations = assess_interactions(bundle["frames"], bundle["collision_callbacks"],
                                           Termination(**bundle["termination"]),
                                           fixed_delta_seconds=bundle["fixed_delta_seconds"])
        if observations != report["observations"]:
            raise ValueError(f"offline observations differ from saved report: {directory}")
        case_inputs.append((directory, bundle, observations, report))
        result = tracker.observe(bundle, observations)
        if result["pilot_observations"] is not None:
            current = result["pilot_observations"]
            previous = len(preview_input)
            preview_input.update(current["input_cells"])
            preview_behavior.add(current["behavior"]["cell"])
            result["preview_progress"] = {
                "new_input_pairs": len(preview_input) - previous,
                "input_after": len(preview_input),
                "behavior_after": len(preview_behavior),
            }
        result.update({"run_id": directory.name, "scenario_id": bundle["scenario_id"],
                       "evidence_status": observations["evidence_status"],
                       "observed_collision_episodes": len(observations["collision_episodes"]),
                       "evidence_sha256": report["evidence_sha256"], "variant": report["variant"]})
        if "video" in report and not args.skip_video:
            output = args.output / f"{report['variant']}_{directory.name}_metrics.mp4"
            result["overlay"] = annotate_run(
                directory, output, report["video"], bundle, observations, report["variant"],
                coverage=result,
            )
        results.append(result)
    report_path = args.output / "coverage_preview.json"
    combined = None
    if args.combined_video:
        clips = [args.output / result["overlay"]["file"] for result in results if "overlay" in result]
        if len(clips) != len(results) or len(clips) < 2:
            raise ValueError("combined coverage video requires recordings for every run and at least two runs")
        output = args.output / "phase10_coverage_demo.mp4"
        combined = {"file": output.name, "frames": join_clips(clips, output),
                    "sha256": sha256_file(output)}
    report_path.write_text(json.dumps({
        "definition": DEFINITION, "definition_sha256": definition_hash(),
        "declared_input_pair_count": declared_input_count(), "runs": results,
        "accepted_input_pairs": sorted(tracker.input), "accepted_behavior_cells": sorted(tracker.behavior),
        "combined_video": combined,
    }, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    corpus = build_pilot_corpus(case_inputs, FACTORY.resolve())
    (args.output / "pilot_corpus.json").write_text(
        json.dumps(corpus, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(report_path)


if __name__ == "__main__":
    main()
