#!/usr/bin/env python3
"""
PTP Baseline Synchronization Tests

Tests fundamental PTP synchronization accuracy under ideal network conditions.
Target: ≤ ±200 ns offset under no network impairments.
"""

import time
import pytest
import logging
from conftest import assert_ptp_synchronized

logger = logging.getLogger(__name__)

@pytest.mark.ptp_baseline
class TestPTPBaseline:
    """Test PTP baseline synchronization performance."""
    
    def test_initial_synchronization(self, ptp_monitor, test_metrics):
        """Test that PTP achieves initial synchronization within timeout."""
        test_metrics.time_checkpoint("test_start")
        
        # Wait for initial synchronization
        sync_achieved = ptp_monitor.wait_for_sync(timeout_seconds=30, threshold_ns=1000)
        test_metrics.record("initial_sync_achieved", sync_achieved)
        test_metrics.time_checkpoint("initial_sync_complete")
        
        assert sync_achieved, "PTP failed to achieve initial synchronization within 30 seconds"
        
        # Verify synchronization quality
        final_offset = ptp_monitor.get_offset_ns()
        test_metrics.record("final_offset_ns", final_offset)
        
        assert final_offset is not None, "Could not measure final PTP offset"
        assert abs(final_offset) <= 1000, f"Initial sync offset {final_offset}ns exceeds ±1µs"
        
        logger.info(f"Initial synchronization achieved: {final_offset}ns offset")

    def test_baseline_accuracy_200ns(self, ptp_monitor, test_metrics):
        """Test baseline accuracy target of ±200ns under ideal conditions."""
        test_metrics.time_checkpoint("test_start")
        
        # Ensure we start synchronized
        assert ptp_monitor.wait_for_sync(timeout_seconds=10), "PTP not synchronized"
        
        # Collect metrics over 30 seconds for statistical analysis
        logger.info("Collecting baseline accuracy metrics for 30 seconds...")
        metrics = ptp_monitor.collect_metrics(duration_seconds=30)
        
        test_metrics.record("baseline_metrics", metrics)
        test_metrics.time_checkpoint("metrics_collection_complete")
        
        # Analyze results
        assert metrics['count'] > 0, "No PTP samples collected"
        
        # Check that ALL samples are within ±200ns (strict baseline requirement)
        max_absolute_offset = max(abs(offset) for offset in metrics['samples'])
        test_metrics.record("max_absolute_offset_ns", max_absolute_offset)
        test_metrics.record("mean_offset_ns", metrics['mean_ns'])
        test_metrics.record("std_offset_ns", metrics['std_ns'])
        test_metrics.record("p95_offset_ns", metrics['p95_ns'])
        test_metrics.record("p99_offset_ns", metrics['p99_ns'])
        
        # Baseline requirements
        assert max_absolute_offset <= 200, f"Max offset {max_absolute_offset}ns exceeds baseline ±200ns"
        assert abs(metrics['mean_ns']) <= 100, f"Mean offset {metrics['mean_ns']}ns indicates systematic bias"
        assert metrics['std_ns'] <= 50, f"Standard deviation {metrics['std_ns']}ns indicates excessive jitter"
        
        logger.info(f"Baseline accuracy verified: max={max_absolute_offset}ns, mean={metrics['mean_ns']:.1f}ns, std={metrics['std_ns']:.1f}ns")

    def test_sync_stability_10min(self, ptp_monitor, test_metrics):
        """Test synchronization stability over 10 minutes."""
        test_metrics.time_checkpoint("test_start")
        
        # This is a long-running test - we'll sample every 10 seconds
        duration_seconds = 600  # 10 minutes
        sample_interval = 10    # 10 seconds
        
        logger.info(f"Starting {duration_seconds//60}-minute stability test...")
        
        samples = []
        timestamps = []
        start_time = time.time()
        
        while (time.time() - start_time) < duration_seconds:
            current_time = time.time()
            offset = ptp_monitor.get_offset_ns()
            
            if offset is not None:
                samples.append(offset)
                timestamps.append(current_time)
                logger.info(f"Stability sample at {current_time - start_time:.1f}s: {offset}ns")
            
            time.sleep(sample_interval)
        
        test_metrics.record("stability_samples", samples)
        test_metrics.record("stability_timestamps", timestamps)
        test_metrics.time_checkpoint("stability_test_complete")
        
        # Analyze stability
        assert len(samples) >= 50, f"Insufficient samples collected: {len(samples)}"
        
        import numpy as np
        samples_array = np.array(samples)
        
        max_drift = np.max(samples_array) - np.min(samples_array)
        mean_offset = np.mean(samples_array)
        std_offset = np.std(samples_array)
        
        test_metrics.record("max_drift_ns", float(max_drift))
        test_metrics.record("long_term_mean_ns", float(mean_offset))
        test_metrics.record("long_term_std_ns", float(std_offset))
        
        # Stability requirements
        assert max_drift <= 2000, f"Max drift {max_drift}ns over 10min exceeds ±2µs"
        assert abs(mean_offset) <= 500, f"Long-term mean offset {mean_offset}ns indicates drift"
        assert std_offset <= 300, f"Long-term std deviation {std_offset}ns indicates instability"
        
        logger.info(f"Stability verified: drift={max_drift}ns, mean={mean_offset:.1f}ns, std={std_offset:.1f}ns")

    def test_rapid_convergence(self, ptp_monitor, test_metrics, network_simulator):
        """Test rapid convergence after network reset."""
        test_metrics.time_checkpoint("test_start")
        
        # Ensure initial sync
        assert ptp_monitor.wait_for_sync(timeout_seconds=10), "Initial PTP sync failed"
        
        # Simulate network disruption by resetting
        logger.info("Simulating network disruption...")
        network_simulator.reset()
        time.sleep(2)  # Brief disruption
        
        test_metrics.time_checkpoint("disruption_applied")
        
        # Measure time to re-converge
        convergence_start = time.time()
        converged = ptp_monitor.wait_for_sync(timeout_seconds=60, threshold_ns=1000)
        convergence_time = time.time() - convergence_start
        
        test_metrics.record("convergence_achieved", converged)
        test_metrics.record("convergence_time_s", convergence_time)
        test_metrics.time_checkpoint("convergence_complete")
        
        assert converged, f"Failed to reconverge within 60 seconds"
        assert convergence_time <= 30, f"Convergence time {convergence_time:.1f}s exceeds 30s target"
        
        # Verify final accuracy
        final_offset = ptp_monitor.get_offset_ns()
        test_metrics.record("post_convergence_offset_ns", final_offset)
        
        assert final_offset is not None and abs(final_offset) <= 1000, \
            f"Post-convergence offset {final_offset}ns exceeds ±1µs"
        
        logger.info(f"Rapid convergence verified: {convergence_time:.1f}s to {final_offset}ns")

    def test_baseline_statistics(self, ptp_monitor, test_metrics):
        """Comprehensive statistical analysis of baseline performance."""
        test_metrics.time_checkpoint("test_start")
        
        # Collect high-resolution metrics for statistical analysis
        logger.info("Collecting high-resolution metrics for 60 seconds...")
        metrics = ptp_monitor.collect_metrics(duration_seconds=60)
        
        test_metrics.record("statistical_metrics", metrics)
        test_metrics.time_checkpoint("statistics_complete")
        
        assert metrics['count'] >= 500, f"Insufficient samples for statistics: {metrics['count']}"
        
        import numpy as np
        samples = np.array(metrics['samples'])
        
        # Calculate comprehensive statistics
        stats = {
            'count': len(samples),
            'mean_ns': float(np.mean(samples)),
            'median_ns': float(np.median(samples)),
            'std_ns': float(np.std(samples)),
            'var_ns2': float(np.var(samples)),
            'min_ns': float(np.min(samples)),
            'max_ns': float(np.max(samples)),
            'range_ns': float(np.max(samples) - np.min(samples)),
            'p1_ns': float(np.percentile(samples, 1)),
            'p5_ns': float(np.percentile(samples, 5)),
            'p95_ns': float(np.percentile(samples, 95)),
            'p99_ns': float(np.percentile(samples, 99)),
            'p99_9_ns': float(np.percentile(samples, 99.9))
        }
        
        test_metrics.record("baseline_statistics", stats)
        
        # Validate statistical properties
        assert abs(stats['mean_ns']) <= 50, f"Mean offset {stats['mean_ns']}ns indicates bias"
        assert stats['std_ns'] <= 100, f"Standard deviation {stats['std_ns']}ns exceeds baseline"
        assert stats['p99_ns'] <= 500, f"99th percentile {stats['p99_ns']}ns exceeds baseline"
        assert stats['range_ns'] <= 1000, f"Total range {stats['range_ns']}ns exceeds baseline"
        
        # Check for outliers (should be very rare in baseline conditions)
        outliers = np.sum(np.abs(samples) > 500)
        outlier_rate = outliers / len(samples) * 100
        test_metrics.record("outlier_count", int(outliers))
        test_metrics.record("outlier_rate_percent", float(outlier_rate))
        
        assert outlier_rate <= 0.1, f"Outlier rate {outlier_rate:.2f}% exceeds 0.1%"
        
        logger.info(f"Statistical validation passed: mean={stats['mean_ns']:.1f}ns, "
                   f"std={stats['std_ns']:.1f}ns, p99={stats['p99_ns']:.1f}ns")

    def test_export_baseline_metrics(self, test_metrics):
        """Export baseline test metrics for analysis."""
        test_metrics.time_checkpoint("export_start")
        
        # Export metrics to artifacts directory
        test_metrics.export_json("/artifacts/baseline_test_metrics.json")
        
        summary = test_metrics.get_summary()
        logger.info(f"Baseline test completed in {summary['total_duration_s']:.1f}s")
        logger.info(f"Exported {summary['metric_count']} metrics to artifacts")
        
        test_metrics.time_checkpoint("export_complete") 