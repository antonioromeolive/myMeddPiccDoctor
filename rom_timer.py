# ------------------------------------------------------------------------------
# File:          rom_timer.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
Simple Timer Module - Easy timing for any Python script
Usage: 
    from simple_timer import start_timer, stop_timer, print_summary
    
    start_timer("Loading data")
    # ... your code ...
    stop_timer("Loading data")
"""

import time
from datetime import datetime
from typing import Dict, List

# Global storage for timers
_active_timers: Dict[str, float] = {}
_completed_timers: List[Dict] = []
_script_start = time.perf_counter()

def start_timer(description: str) -> None:
    """Start a timer with a description"""
    _active_timers[description] = time.perf_counter()
    print(f"⏱️  Starting: {description}")

def stop_timer(description: str) -> float:
    """Stop a timer and return elapsed time in seconds"""
    if description not in _active_timers:
        print(f"❌ Timer '{description}' was not started")
        return 0
    
    start_time = _active_timers.pop(description)
    elapsed = time.perf_counter() - start_time
    
    # Store completed timer info
    _completed_timers.append({
        'description': description,
        'elapsed': elapsed,
        'timestamp': datetime.now()
    })
    
    # Format and print
    elapsed_str = format_time(elapsed)
    print(f"✓  Completed: {description} - {elapsed_str}")
    
    return elapsed

def format_time(seconds: float) -> str:
    """Format seconds into human readable string"""
    if seconds < 0.001:
        return f"{seconds*1000000:.0f}μs"
    elif seconds < 1:
        return f"{seconds*1000:.1f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        mins = int(seconds // 60)
        secs = seconds % 60
        return f"{mins}m {secs:.1f}s"
    else:
        hours = int(seconds // 3600)
        mins = int((seconds % 3600) // 60)
        return f"{hours}h {mins}m"

def print_summary_timer() -> None:
    """Print a summary of all completed timers"""
    if not _completed_timers:
        print("No timers recorded")
        return
    
    total_runtime = time.perf_counter() - _script_start
    
    print("\n" + "="*60)
    print("TIMING SUMMARY")
    print("="*60)
    print(f"Total script runtime: {format_time(total_runtime)}\n")
    
    # Group by description and calculate stats
    timer_stats = {}
    for timer in _completed_timers:
        desc = timer['description']
        if desc not in timer_stats:
            timer_stats[desc] = []
        timer_stats[desc].append(timer['elapsed'])
    
    # Print stats for each unique timer
    for desc, times in timer_stats.items():
        count = len(times)
        total = sum(times)
        avg = total / count
        
        if count == 1:
            print(f"{desc}: {format_time(total)}")
        else:
            print(f"{desc}:")
            print(f"  Calls: {count}")
            print(f"  Total: {format_time(total)}")
            print(f"  Average: {format_time(avg)}")
            if count > 1:
                print(f"  Min: {format_time(min(times))}")
                print(f"  Max: {format_time(max(times))}")
    
    print("="*60)

