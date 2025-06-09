#!/usr/bin/env python3
"""
PTP Jitter Tolerance Tests

Tests PTP synchronization performance under network jitter conditions.
Target: ≤ ±5 µs offset with ±200 µs network jitter (normal distribution, σ=30 µs).
"""

import time
import pytest
import logging

logger = logging.getLogger(__name__)

@pytest.mark.ptp_jitter
class TestPTPJitterTolerance:
    """Test PTP performance under network jitter conditions."""
    
    def test_jitter_200us_normal_distribution(self, ptp_monitor, network_simulator, test_metrics):
        """Test PTP under ±200µs jitter with normal distribution."""
        test_metrics.time_checkpoint("test_start")
        
        # Establish baseline sync first
        assert ptp_monitor.wait_for_sync(timeout_seconds=10), "Initial PTP sync failed"
        
        # Apply network jitter: ±200µs, normal distribution, σ=30µs
        logger.info("Applying ±200µs network jitter (normal distribution)...")
        jitter_applied = network_simulator.apply_jitter(0.2, "normal")  # 0.2ms = 200µs
        test_metrics.record("jitter_applied", jitter_applied)
        
        assert jitter_applied, "Failed to apply network jitter"
        
        # Wait for PTP to adapt to jitter conditions
        time.sleep(30)
        test_metrics.time_checkpoint("jitter_adaptation_complete")
        
        # Collect metrics under jitter conditions for 2 minutes
        logger.info("Collecting metrics under jitter conditions for 120 seconds...")
        metrics = ptp_monitor.collect_metrics(duration_seconds=120)
        
        test_metrics.record("jitter_metrics", metrics)
        test_metrics.time_checkpoint("jitter_metrics_complete")
        
        assert metrics['count'] > 0, "No PTP samples collected under jitter"
        
        # Analyze jitter tolerance
        max_absolute_offset = max(abs(offset) for offset in metrics['samples'])
        test_metrics.record("max_offset_under_jitter_ns", max_absolute_offset)
        test_metrics.record("mean_offset_jitter_ns", metrics['mean_ns'])
        test_metrics.record("std_offset_jitter_ns", metrics['std_ns'])
        test_metrics.record("p95_offset_jitter_ns", metrics['p95_ns'])
        test_metrics.record("p99_offset_jitter_ns", metrics['p99_ns'])
        
        # Jitter tolerance requirements (relaxed from baseline)
        assert max_absolute_offset <= 5000, f"Max offset {max_absolute_offset}ns exceeds ±5µs under jitter"
        assert abs(metrics['mean_ns']) <= 1000, f"Mean offset {metrics['mean_ns']}ns indicates poor adaptation"
        assert metrics['p95_ns'] <= 3000, f"95th percentile {metrics['p95_ns']}ns exceeds 3µs"
        assert metrics['p99_ns'] <= 4000, f"99th percentile {metrics['p99_ns']}ns exceeds 4µs"
        
        logger.info(f"Jitter tolerance verified: max={max_absolute_offset}ns, "
                   f"mean={metrics['mean_ns']:.1f}ns, p95={metrics['p95_ns']:.1f}ns")

    def test_variable_jitter_adaptation(self, ptp_monitor, network_simulator, test_metrics):
        """Test PTP adaptation to varying jitter levels."""
        test_metrics.time_checkpoint("test_start")
        
        assert ptp_monitor.wait_for_sync(timeout_seconds=10), "Initial sync failed"
        
        jitter_levels = [0.05, 0.1, 0.2, 0.4, 0.2, 0.1]  # ms (50µs to 400µs)
        adaptation_metrics = []
        
        for i, jitter_ms in enumerate(jitter_levels):
            logger.info(f"Testing jitter level {i+1}/6: ±{jitter_ms*1000:.0f}µs")
            
            # Apply new jitter level
            network_simulator.apply_jitter(jitter_ms, "normal")
            
            # Allow adaptation time
            time.sleep(20)
            
            # Measure adaptation quality
            adaptation_start = time.time()
            sync_achieved = ptp_monitor.wait_for_sync(timeout_seconds=30, threshold_ns=2000)
            adaptation_time = time.time() - adaptation_start
            
            # Collect short metrics sample
            sample_metrics = ptp_monitor.collect_metrics(duration_seconds=15)
            
            level_metrics = {
                'jitter_level_us': jitter_ms * 1000,
                'adaptation_achieved': sync_achieved,
                'adaptation_time_s': adaptation_time,
                'sample_count': sample_metrics['count'],
                'max_offset_ns': max(abs(x) for x in sample_metrics['samples']) if sample_metrics['samples'] else None,
                'mean_offset_ns': sample_metrics.get('mean_ns', None),
                'std_offset_ns': sample_metrics.get('std_ns', None)
            }
            
            adaptation_metrics.append(level_metrics)
            
            # Verify adaptation succeeded
            assert sync_achieved, f"Failed to adapt to {jitter_ms*1000:.0f}µs jitter level"
            
            if level_metrics['max_offset_ns'] is not None:
                expected_max = min(10000, 1000 + jitter_ms * 5000)  # Scale with jitter
                assert level_metrics['max_offset_ns'] <= expected_max, \
                    f"Offset {level_metrics['max_offset_ns']}ns exceeds expected {expected_max}ns at {jitter_ms*1000:.0f}µs jitter"
        
        test_metrics.record("adaptation_metrics", adaptation_metrics)
        test_metrics.time_checkpoint("variable_jitter_complete")
        
        logger.info("Variable jitter adaptation test completed successfully")

    def test_jitter_with_delay_combination(self, ptp_monitor, network_simulator, test_metrics):
        """Test PTP under combined jitter and fixed delay."""
        test_metrics.time_checkpoint("test_start")
        
        assert ptp_monitor.wait_for_sync(timeout_seconds=10), "Initial sync failed"
        
        # Apply combined impairments: 5ms fixed delay + ±100µs jitter
        logger.info("Applying combined 5ms delay + ±100µs jitter...")
        
        delay_applied = network_simulator.apply_delay(5.0)  # 5ms
        jitter_applied = network_simulator.apply_jitter(0.1, "normal")  # ±100µs
        
        test_metrics.record("delay_applied", delay_applied)
        test_metrics.record("jitter_applied", jitter_applied)
        
        assert delay_applied and jitter_applied, "Failed to apply combined impairments"
        
        # Allow extended adaptation time for combined impairments
        time.sleep(60)
        test_metrics.time_checkpoint("combined_adaptation_complete")
        
        # Verify PTP can handle combined impairments
        sync_achieved = ptp_monitor.wait_for_sync(timeout_seconds=60, threshold_ns=20000)  # 20µs threshold
        test_metrics.record("combined_sync_achieved", sync_achieved)
        
        assert sync_achieved, "PTP failed to sync under combined delay+jitter"
        
        # Collect metrics under combined conditions
        combined_metrics = ptp_monitor.collect_metrics(duration_seconds=90)
        test_metrics.record("combined_metrics", combined_metrics)
        
        # Combined impairment tolerance (more relaxed)
        if combined_metrics['samples']:
            max_offset = max(abs(x) for x in combined_metrics['samples'])
            test_metrics.record("max_combined_offset_ns", max_offset)
            
            # With 5ms RTT + jitter, allow up to ±20µs
            assert max_offset <= 20000, f"Combined offset {max_offset}ns exceeds ±20µs"
            
            logger.info(f"Combined impairment tolerance verified: {max_offset}ns")

    def test_jitter_burst_handling(self, ptp_monitor, network_simulator, test_metrics):
        """Test PTP handling of jitter bursts."""
        test_metrics.time_checkpoint("test_start")
        
        assert ptp_monitor.wait_for_sync(timeout_seconds=10), "Initial sync failed"
        
        # Create a burst scenario: baseline -> high jitter -> baseline
        scenarios = [
            ("baseline", 0.0),
            ("burst_start", 0.5),      # 500µs jitter burst
            ("burst_peak", 1.0),       # 1ms jitter peak
            ("burst_decay", 0.3),      # Decay back
            ("baseline_return", 0.0)   # Return to baseline
        ]
        
        burst_results = []
        
        for scenario_name, jitter_ms in scenarios:
            logger.info(f"Jitter burst scenario: {scenario_name} (±{jitter_ms*1000:.0f}µs)")
            
            if jitter_ms > 0:
                network_simulator.apply_jitter(jitter_ms, "normal")
            else:
                network_simulator.reset()
            
            # Short adaptation period
            time.sleep(15)
            
            # Measure response
            scenario_metrics = ptp_monitor.collect_metrics(duration_seconds=20)
            
            if scenario_metrics['samples']:
                result = {
                    'scenario': scenario_name,
                    'jitter_level_us': jitter_ms * 1000,
                    'sample_count': scenario_metrics['count'],
                    'max_offset_ns': max(abs(x) for x in scenario_metrics['samples']),
                    'mean_offset_ns': scenario_metrics.get('mean_ns', 0),
                    'std_offset_ns': scenario_metrics.get('std_ns', 0)
                }
                burst_results.append(result)
                
                # Verify PTP maintains reasonable performance
                if jitter_ms <= 0.5:  # Up to 500µs jitter
                    assert result['max_offset_ns'] <= 10000, \
                        f"Offset {result['max_offset_ns']}ns too high for {jitter_ms*1000:.0f}µs jitter"
                elif jitter_ms <= 1.0:  # Up to 1ms jitter  
                    assert result['max_offset_ns'] <= 25000, \
                        f"Offset {result['max_offset_ns']}ns too high for burst condition"
        
        test_metrics.record("burst_results", burst_results)
        test_metrics.time_checkpoint("jitter_burst_complete")
        
        # Verify return to baseline
        final_baseline = burst_results[-1]
        assert final_baseline['max_offset_ns'] <= 2000, \
            f"Failed to return to baseline: {final_baseline['max_offset_ns']}ns"
        
        logger.info("Jitter burst handling test completed successfully")

    def test_jitter_statistical_analysis(self, ptp_monitor, network_simulator, test_metrics):
        """Comprehensive statistical analysis under jitter conditions."""
        test_metrics.time_checkpoint("test_start")
        
        assert ptp_monitor.wait_for_sync(timeout_seconds=10), "Initial sync failed"
        
        # Apply moderate jitter for statistical analysis
        network_simulator.apply_jitter(0.15, "normal")  # ±150µs
        time.sleep(30)  # Adaptation
        
        # Collect extended metrics for robust statistics
        logger.info("Collecting extended metrics for statistical analysis...")
        stats_metrics = ptp_monitor.collect_metrics(duration_seconds=180)  # 3 minutes
        
        test_metrics.record("jitter_statistical_metrics", stats_metrics)
        test_metrics.time_checkpoint("statistical_analysis_complete")
        
        assert stats_metrics['count'] >= 1500, "Insufficient samples for robust statistics"
        
        import numpy as np
        samples = np.array(stats_metrics['samples'])
        
        # Advanced statistical analysis
        advanced_stats = {
            'sample_count': len(samples),
            'mean_ns': float(np.mean(samples)),
            'median_ns': float(np.median(samples)),
            'std_ns': float(np.std(samples)),
            'var_ns2': float(np.var(samples)),
            'skewness': float(self._calculate_skewness(samples)),
            'kurtosis': float(self._calculate_kurtosis(samples)),
            'range_ns': float(np.ptp(samples)),  # Peak-to-peak
            'iqr_ns': float(np.percentile(samples, 75) - np.percentile(samples, 25)),
            'percentiles': {
                'p1': float(np.percentile(samples, 1)),
                'p5': float(np.percentile(samples, 5)),
                'p10': float(np.percentile(samples, 10)),
                'p25': float(np.percentile(samples, 25)),
                'p50': float(np.percentile(samples, 50)),
                'p75': float(np.percentile(samples, 75)),
                'p90': float(np.percentile(samples, 90)),
                'p95': float(np.percentile(samples, 95)),
                'p99': float(np.percentile(samples, 99)),
                'p99_9': float(np.percentile(samples, 99.9))
            }
        }
        
        test_metrics.record("advanced_jitter_statistics", advanced_stats)
        
        # Statistical validation under jitter
        assert abs(advanced_stats['mean_ns']) <= 500, "Mean indicates systematic bias under jitter"
        assert advanced_stats['std_ns'] <= 2000, "Standard deviation too high under jitter"
        assert advanced_stats['percentiles']['p95'] <= 4000, "95th percentile exceeds tolerance"
        assert abs(advanced_stats['skewness']) <= 2.0, "Distribution significantly skewed"
        assert advanced_stats['kurtosis'] <= 10.0, "Distribution has excessive kurtosis"
        
        logger.info(f"Jitter statistics validated: mean={advanced_stats['mean_ns']:.1f}ns, "
                   f"std={advanced_stats['std_ns']:.1f}ns, p95={advanced_stats['percentiles']['p95']:.1f}ns")

    def _calculate_skewness(self, data):
        """Calculate skewness of data distribution."""
        import numpy as np
        n = len(data)
        mean = np.mean(data)
        std = np.std(data)
        return (n / ((n-1) * (n-2))) * np.sum(((data - mean) / std) ** 3)

    def _calculate_kurtosis(self, data):
        """Calculate kurtosis of data distribution."""
        import numpy as np
        n = len(data)
        mean = np.mean(data)
        std = np.std(data)
        return (n * (n+1) / ((n-1) * (n-2) * (n-3))) * np.sum(((data - mean) / std) ** 4) - 3 * (n-1)**2 / ((n-2) * (n-3))

    def test_export_jitter_metrics(self, test_metrics):
        """Export jitter test metrics for analysis."""
        test_metrics.time_checkpoint("export_start")
        
        # Export metrics to artifacts directory
        test_metrics.export_json("/artifacts/jitter_test_metrics.json")
        
        summary = test_metrics.get_summary()
        logger.info(f"Jitter test completed in {summary['total_duration_s']:.1f}s")
        
        test_metrics.time_checkpoint("export_complete") 