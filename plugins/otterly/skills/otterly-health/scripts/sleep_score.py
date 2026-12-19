#!/usr/bin/env python3
"""Otterly Health sleep score: duration 50 + regularity 30 + interruptions 20.

Usage: sleep_score.py --hours 7.5 --regularity 0.8 --interruptions 2
regularity: 0..1 how close bed/wake times are to the user's usual schedule.
"""
import argparse

def score(hours: float, regularity: float, interruptions: int) -> int:
    duration = 50 * min(hours / 8.0, 1.0)
    regular = 30 * max(0.0, min(regularity, 1.0))
    calm = max(0.0, 20 - 5 * max(interruptions, 0))
    return round(duration + regular + calm)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--hours", type=float, required=True)
    p.add_argument("--regularity", type=float, default=0.8)
    p.add_argument("--interruptions", type=int, default=0)
    a = p.parse_args()
    print(score(a.hours, a.regularity, a.interruptions))
