#!/bin/bash
#
# PTP Packet Capture Utility
# Captures IEEE 1588 PTP packets for detailed analysis
#

set -euo pipefail

# Configuration
INTERFACE=${1:-eth0}
DURATION=${2:-60}
OUTPUT_DIR=${3:-/artifacts}
FILENAME="ptp-capture-$(date +%Y%m%d-%H%M%S).pcap"

echo "Starting PTP packet capture..."
echo "Interface: $INTERFACE"
echo "Duration: ${DURATION}s"
echo "Output: $OUTPUT_DIR/$FILENAME"

# Create output directory if it doesn't exist
mkdir -p "$OUTPUT_DIR"

# Capture PTP packets (ports 319 and 320)
tcpdump -i "$INTERFACE" \
    -w "$OUTPUT_DIR/$FILENAME" \
    -G "$DURATION" \
    -W 1 \
    '(port 319 or port 320)' \
    2>/dev/null &

CAPTURE_PID=$!

# Wait for capture to complete
sleep "$DURATION"

# Ensure tcpdump has finished
wait $CAPTURE_PID 2>/dev/null || true

echo "Capture complete: $OUTPUT_DIR/$FILENAME"

# Generate packet statistics
if command -v tshark >/dev/null 2>&1; then
    echo "Generating packet statistics..."
    tshark -r "$OUTPUT_DIR/$FILENAME" \
        -q -z conv,ip 2>/dev/null > "$OUTPUT_DIR/ptp-stats-$(date +%Y%m%d-%H%M%S).txt" || true
fi

echo "PTP packet capture finished successfully" 