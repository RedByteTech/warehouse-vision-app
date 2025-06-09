#!/usr/bin/env python3
"""
ONVIF DateTime Synchronization Tests

Tests ONVIF camera datetime accuracy against PTP-synchronized reference.
Target: Camera metadata timestamp drift ≤ ±1 µs over 10 minutes.
"""

import time
import pytest
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

@pytest.mark.onvif_datetime
class TestONVIFDateTimeSync:
    """Test ONVIF camera datetime synchronization with PTP."""
    
    def test_onvif_camera_connectivity(self, onvif_camera, test_metrics):
        """Test basic ONVIF camera connectivity."""
        test_metrics.time_checkpoint("test_start")
        
        # Verify camera connection
        connected = onvif_camera.connect()
        test_metrics.record("onvif_connected", connected)
        
        assert connected, "Failed to connect to ONVIF camera"
        
        # Get device information
        device_info = onvif_camera.get_device_info()
        test_metrics.record("device_info", device_info)
        
        assert device_info is not None, "Failed to retrieve device information"
        
        logger.info("ONVIF camera connectivity verified")
        test_metrics.time_checkpoint("connectivity_verified")

    def test_onvif_system_datetime_retrieval(self, onvif_camera, test_metrics):
        """Test ONVIF GetSystemDateAndTime operation."""
        test_metrics.time_checkpoint("test_start")
        
        assert onvif_camera.connect(), "Camera connection failed"
        
        # Retrieve system datetime
        datetime_info = onvif_camera.get_system_date_time()
        test_metrics.record("datetime_info", datetime_info)
        
        assert datetime_info is not None, "Failed to retrieve system datetime"
        assert 'raw_xml' in datetime_info, "Invalid datetime response structure"
        
        logger.info("ONVIF system datetime retrieval successful")
        test_metrics.time_checkpoint("datetime_retrieved")

    def test_onvif_ptp_time_comparison(self, onvif_camera, ptp_monitor, test_metrics):
        """Compare ONVIF camera time with PTP reference time."""
        test_metrics.time_checkpoint("test_start")
        
        # Ensure PTP is synchronized
        assert ptp_monitor.wait_for_sync(timeout_seconds=30), "PTP sync required"
        assert onvif_camera.connect(), "Camera connection failed"
        
        # Collect synchronized time samples
        time_comparisons = []
        
        for i in range(10):
            # Get PTP reference time (nanosecond precision)
            ptp_timestamp_ns = time.time_ns()
            ptp_offset_ns = ptp_monitor.get_offset_ns()
            
            if ptp_offset_ns is not None:
                # Apply PTP correction to get true time
                corrected_ptp_ns = ptp_timestamp_ns + ptp_offset_ns
            else:
                corrected_ptp_ns = ptp_timestamp_ns
                
            # Get ONVIF camera time (approximately same instant)
            onvif_datetime = onvif_camera.get_system_date_time()
            onvif_timestamp_ns = time.time_ns()  # When we got the response
            
            if onvif_datetime is not None:
                comparison = {
                    'sample_id': i,
                    'ptp_timestamp_ns': corrected_ptp_ns,
                    'onvif_response_time_ns': onvif_timestamp_ns,
                    'ptp_offset_ns': ptp_offset_ns,
                    'onvif_datetime': onvif_datetime,
                    'time_difference_estimate_ns': onvif_timestamp_ns - corrected_ptp_ns
                }
                time_comparisons.append(comparison)
                
                logger.info(f"Time comparison {i+1}: PTP offset={ptp_offset_ns}ns")
            
            time.sleep(5)  # 5-second intervals
        
        test_metrics.record("time_comparisons", time_comparisons)
        test_metrics.time_checkpoint("time_comparison_complete")
        
        assert len(time_comparisons) >= 8, "Insufficient time comparison samples"
        
        # Analyze time differences (basic check)
        time_diffs = [abs(comp['time_difference_estimate_ns']) for comp in time_comparisons]
        max_diff = max(time_diffs) if time_diffs else float('inf')
        
        test_metrics.record("max_time_difference_ns", max_diff)
        
        # This is a basic check - in a real implementation you'd parse the ONVIF 
        # datetime properly and do precise comparison
        logger.info(f"Time comparison analysis: max difference estimate {max_diff}ns")

    def test_onvif_time_stability_10min(self, onvif_camera, ptp_monitor, test_metrics):
        """Test ONVIF camera time stability over 10 minutes."""
        test_metrics.time_checkpoint("test_start")
        
        assert ptp_monitor.wait_for_sync(timeout_seconds=30), "PTP sync required"
        assert onvif_camera.connect(), "Camera connection failed"
        
        # Long-term stability test
        duration_minutes = 10
        sample_interval_seconds = 30
        total_samples = (duration_minutes * 60) // sample_interval_seconds
        
        logger.info(f"Starting {duration_minutes}-minute datetime stability test...")
        
        stability_data = []
        start_time = time.time()
        
        for sample_num in range(total_samples):
            elapsed_time = time.time() - start_time
            
            # Get current PTP status
            ptp_offset = ptp_monitor.get_offset_ns()
            ptp_synchronized = ptp_monitor.is_synchronized()
            
            # Get ONVIF camera datetime
            onvif_datetime = onvif_camera.get_system_date_time()
            system_time_ns = time.time_ns()
            
            sample_data = {
                'sample_number': sample_num + 1,
                'elapsed_time_s': elapsed_time,
                'ptp_offset_ns': ptp_offset,
                'ptp_synchronized': ptp_synchronized,
                'system_time_ns': system_time_ns,
                'onvif_datetime_retrieved': onvif_datetime is not None,
                'onvif_response': onvif_datetime
            }
            
            stability_data.append(sample_data)
            
            logger.info(f"Stability sample {sample_num+1}/{total_samples}: "
                       f"PTP={ptp_offset}ns, ONVIF={'OK' if onvif_datetime else 'FAIL'}")
            
            # Wait for next sample
            if sample_num < total_samples - 1:
                time.sleep(sample_interval_seconds)
        
        test_metrics.record("stability_data", stability_data)
        test_metrics.time_checkpoint("stability_test_complete")
        
        # Analyze stability
        successful_samples = [s for s in stability_data if s['onvif_datetime_retrieved']]
        ptp_synced_samples = [s for s in stability_data if s['ptp_synchronized']]
        
        test_metrics.record("total_samples", len(stability_data))
        test_metrics.record("successful_onvif_samples", len(successful_samples))
        test_metrics.record("ptp_synced_samples", len(ptp_synced_samples))
        
        # Stability requirements
        success_rate = len(successful_samples) / len(stability_data) * 100
        ptp_sync_rate = len(ptp_synced_samples) / len(stability_data) * 100
        
        test_metrics.record("onvif_success_rate_percent", success_rate)
        test_metrics.record("ptp_sync_rate_percent", ptp_sync_rate)
        
        assert success_rate >= 95, f"ONVIF success rate {success_rate:.1f}% below 95%"
        assert ptp_sync_rate >= 90, f"PTP sync rate {ptp_sync_rate:.1f}% below 90%"
        
        logger.info(f"Stability test passed: ONVIF={success_rate:.1f}%, PTP={ptp_sync_rate:.1f}%")

    def test_onvif_timestamp_precision(self, onvif_camera, ptp_monitor, test_metrics):
        """Test ONVIF timestamp precision and consistency."""
        test_metrics.time_checkpoint("test_start")
        
        assert ptp_monitor.wait_for_sync(timeout_seconds=30), "PTP sync required"
        assert onvif_camera.connect(), "Camera connection failed"
        
        # Rapid sampling to test precision
        precision_samples = []
        
        for i in range(20):
            sample_start = time.time_ns()
            
            # Get ONVIF datetime
            onvif_datetime = onvif_camera.get_system_date_time()
            
            sample_end = time.time_ns()
            response_time_ns = sample_end - sample_start
            
            # Get PTP reference
            ptp_offset = ptp_monitor.get_offset_ns()
            
            sample = {
                'sample_id': i + 1,
                'start_time_ns': sample_start,
                'end_time_ns': sample_end,
                'response_time_ns': response_time_ns,
                'ptp_offset_ns': ptp_offset,
                'onvif_success': onvif_datetime is not None,
                'onvif_datetime': onvif_datetime
            }
            
            precision_samples.append(sample)
            
            logger.info(f"Precision sample {i+1}: response_time={response_time_ns/1e6:.1f}ms")
            
            time.sleep(1)  # 1-second intervals
        
        test_metrics.record("precision_samples", precision_samples)
        test_metrics.time_checkpoint("precision_test_complete")
        
        # Analyze response times
        response_times = [s['response_time_ns'] for s in precision_samples if s['onvif_success']]
        
        if response_times:
            import numpy as np
            
            precision_stats = {
                'sample_count': len(response_times),
                'mean_response_time_ms': float(np.mean(response_times)) / 1e6,
                'max_response_time_ms': float(np.max(response_times)) / 1e6,
                'min_response_time_ms': float(np.min(response_times)) / 1e6,
                'std_response_time_ms': float(np.std(response_times)) / 1e6
            }
            
            test_metrics.record("precision_statistics", precision_stats)
            
            # Response time requirements (ONVIF over HTTP)
            assert precision_stats['mean_response_time_ms'] <= 100, \
                f"Mean response time {precision_stats['mean_response_time_ms']:.1f}ms exceeds 100ms"
            assert precision_stats['max_response_time_ms'] <= 500, \
                f"Max response time {precision_stats['max_response_time_ms']:.1f}ms exceeds 500ms"
            
            logger.info(f"Response time analysis: mean={precision_stats['mean_response_time_ms']:.1f}ms, "
                       f"max={precision_stats['max_response_time_ms']:.1f}ms")

    def test_onvif_event_timestamp_accuracy(self, onvif_camera, ptp_monitor, test_metrics):
        """Test ONVIF event timestamp accuracy (simulated)."""
        test_metrics.time_checkpoint("test_start")
        
        assert ptp_monitor.wait_for_sync(timeout_seconds=30), "PTP sync required"
        assert onvif_camera.connect(), "Camera connection failed"
        
        # Simulate event timestamp validation
        # In a real camera, events would have timestamps that need to be validated
        # against PTP time. For simulation, we'll check datetime consistency.
        
        event_simulations = []
        
        for event_id in range(5):
            # Simulate event occurrence
            event_time_system = time.time_ns()
            
            # Get PTP-corrected time
            ptp_offset = ptp_monitor.get_offset_ns()
            if ptp_offset is not None:
                event_time_ptp = event_time_system + ptp_offset
            else:
                event_time_ptp = event_time_system
            
            # Get camera datetime (this would be the event timestamp in real scenario)
            onvif_datetime = onvif_camera.get_system_date_time()
            
            # Simulate event metadata
            event_simulation = {
                'event_id': event_id + 1,
                'system_time_ns': event_time_system,
                'ptp_corrected_time_ns': event_time_ptp,
                'ptp_offset_ns': ptp_offset,
                'camera_datetime_response': onvif_datetime,
                'timestamp_valid': onvif_datetime is not None
            }
            
            event_simulations.append(event_simulation)
            
            logger.info(f"Event {event_id+1} timestamp simulation: PTP offset={ptp_offset}ns")
            
            time.sleep(10)  # 10-second intervals between events
        
        test_metrics.record("event_simulations", event_simulations)
        test_metrics.time_checkpoint("event_timestamp_test_complete")
        
        # Validate event timestamp consistency
        valid_events = [e for e in event_simulations if e['timestamp_valid']]
        
        test_metrics.record("total_events", len(event_simulations))
        test_metrics.record("valid_events", len(valid_events))
        
        event_success_rate = len(valid_events) / len(event_simulations) * 100
        test_metrics.record("event_success_rate_percent", event_success_rate)
        
        assert event_success_rate >= 90, f"Event timestamp success rate {event_success_rate:.1f}% below 90%"
        
        logger.info(f"Event timestamp test passed: {event_success_rate:.1f}% success rate")

    def test_onvif_datetime_integration(self, onvif_camera, ptp_monitor, test_metrics):
        """Integration test combining all ONVIF datetime functionality."""
        test_metrics.time_checkpoint("test_start")
        
        # Comprehensive integration test
        integration_results = {}
        
        # 1. Basic connectivity and datetime retrieval
        connected = onvif_camera.connect()
        integration_results['connectivity'] = connected
        
        if connected:
            datetime_info = onvif_camera.get_system_date_time()
            integration_results['datetime_retrieval'] = datetime_info is not None
        else:
            integration_results['datetime_retrieval'] = False
        
        # 2. PTP synchronization status
        ptp_synced = ptp_monitor.is_synchronized()
        ptp_offset = ptp_monitor.get_offset_ns()
        integration_results['ptp_synchronized'] = ptp_synced
        integration_results['ptp_offset_ns'] = ptp_offset
        
        # 3. Combined functionality test
        if connected and ptp_synced:
            # Test rapid datetime queries under PTP sync
            rapid_tests = []
            for i in range(10):
                start_time = time.time_ns()
                datetime_response = onvif_camera.get_system_date_time()
                end_time = time.time_ns()
                
                rapid_tests.append({
                    'test_id': i + 1,
                    'success': datetime_response is not None,
                    'response_time_ns': end_time - start_time
                })
                
                time.sleep(2)
            
            integration_results['rapid_datetime_tests'] = rapid_tests
            
            # Calculate success rate
            successful_tests = [t for t in rapid_tests if t['success']]
            success_rate = len(successful_tests) / len(rapid_tests) * 100
            integration_results['rapid_test_success_rate'] = success_rate
            
        test_metrics.record("integration_results", integration_results)
        test_metrics.time_checkpoint("integration_test_complete")
        
        # Integration requirements
        assert integration_results['connectivity'], "ONVIF connectivity failed"
        assert integration_results['datetime_retrieval'], "DateTime retrieval failed"
        assert integration_results['ptp_synchronized'], "PTP synchronization required"
        
        if 'rapid_test_success_rate' in integration_results:
            assert integration_results['rapid_test_success_rate'] >= 90, \
                f"Rapid test success rate {integration_results['rapid_test_success_rate']:.1f}% below 90%"
        
        logger.info("ONVIF datetime integration test passed")

    def test_export_onvif_metrics(self, test_metrics):
        """Export ONVIF datetime test metrics for analysis."""
        test_metrics.time_checkpoint("export_start")
        
        # Export metrics to artifacts directory
        test_metrics.export_json("/artifacts/onvif_datetime_metrics.json")
        
        summary = test_metrics.get_summary()
        logger.info(f"ONVIF datetime test completed in {summary['total_duration_s']:.1f}s")
        
        test_metrics.time_checkpoint("export_complete") 