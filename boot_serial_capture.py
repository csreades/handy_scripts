#!/usr/bin/env python3
"""
Boot Serial Capture - Reconnecting serial monitor for capturing boot messages.

This script automatically reconnects to a COM port after disconnection (e.g., power cycle)
and captures the very first messages from boot. Useful for debugging Ethernet PHY cold boot issues.

Usage:
    python boot_serial_capture.py COM3
    python boot_serial_capture.py COM3 --baud 115200
    python boot_serial_capture.py COM3 --log boot_log.txt
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    print("Error: pyserial not installed. Run: pip install pyserial")
    sys.exit(1)


def get_timestamp():
    """Return current timestamp string."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def list_ports():
    """List available COM ports."""
    ports = serial.tools.list_ports.comports()
    if not ports:
        print("No COM ports found.")
    else:
        print("Available COM ports:")
        for port in ports:
            print(f"  {port.device}: {port.description}")


def wait_for_port(port_name, timeout=None):
    """Wait for a COM port to become available."""
    start = time.time()
    while True:
        ports = [p.device for p in serial.tools.list_ports.comports()]
        if port_name.upper() in [p.upper() for p in ports]:
            return True
        if timeout and (time.time() - start) > timeout:
            return False
        time.sleep(0.1)


def capture_serial(port_name, baud_rate, log_file=None):
    """
    Main capture loop - connects, reads, and reconnects on disconnect.
    """
    log_handle = None
    if log_file:
        log_handle = open(log_file, 'a', encoding='utf-8')
        log_handle.write(f"\n{'='*60}\n")
        log_handle.write(f"Session started: {get_timestamp()}\n")
        log_handle.write(f"Port: {port_name}, Baud: {baud_rate}\n")
        log_handle.write(f"{'='*60}\n\n")
        log_handle.flush()

    print(f"Boot Serial Capture - {port_name} @ {baud_rate} baud")
    print(f"Log file: {log_file or 'None (stdout only)'}")
    print("Press Ctrl+C to exit")
    print("-" * 60)

    connection_count = 0
    ser = None

    try:
        while True:
            # Wait for port to be available
            if ser is None or not ser.is_open:
                print(f"[{get_timestamp()}] Waiting for {port_name}...")

                if not wait_for_port(port_name):
                    time.sleep(0.5)
                    continue

                # Small delay to let the device fully enumerate
                time.sleep(0.2)

                try:
                    ser = serial.Serial(
                        port=port_name,
                        baudrate=baud_rate,
                        timeout=0.1,
                        write_timeout=1.0
                    )
                    connection_count += 1
                    msg = f"[{get_timestamp()}] === CONNECTED (session #{connection_count}) ==="
                    print(msg)
                    if log_handle:
                        log_handle.write(msg + "\n")
                        log_handle.flush()
                except serial.SerialException as e:
                    print(f"[{get_timestamp()}] Connection failed: {e}")
                    time.sleep(0.5)
                    continue

            # Read data
            try:
                if ser.in_waiting > 0:
                    data = ser.read(ser.in_waiting)
                    try:
                        text = data.decode('utf-8', errors='replace')
                    except:
                        text = data.decode('latin-1', errors='replace')

                    # Print with timestamp for each line
                    for line in text.splitlines(keepends=True):
                        timestamp = get_timestamp()
                        output = f"[{timestamp}] {line}"
                        print(output, end='')
                        if log_handle:
                            log_handle.write(output)
                            log_handle.flush()
                else:
                    time.sleep(0.01)  # Small sleep when no data

            except serial.SerialException as e:
                msg = f"[{get_timestamp()}] === DISCONNECTED: {e} ==="
                print(msg)
                if log_handle:
                    log_handle.write(msg + "\n")
                    log_handle.flush()
                ser.close()
                ser = None
                # Quick reconnect attempt
                time.sleep(0.1)

            except OSError as e:
                msg = f"[{get_timestamp()}] === DISCONNECTED (OS error): {e} ==="
                print(msg)
                if log_handle:
                    log_handle.write(msg + "\n")
                    log_handle.flush()
                try:
                    ser.close()
                except:
                    pass
                ser = None
                time.sleep(0.1)

    except KeyboardInterrupt:
        print(f"\n[{get_timestamp()}] Capture stopped by user")
        if log_handle:
            log_handle.write(f"\n[{get_timestamp()}] Capture stopped by user\n")
    finally:
        if ser and ser.is_open:
            ser.close()
        if log_handle:
            log_handle.close()


def main():
    parser = argparse.ArgumentParser(
        description="Boot Serial Capture - Reconnecting serial monitor for boot debugging",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    %(prog)s COM3                      # Capture from COM3 at default baud rate
    %(prog)s COM3 --baud 115200        # Capture with custom baud rate
    %(prog)s COM3 --log boot.txt       # Save output to boot.txt
    %(prog)s --list                    # List available COM ports
        """
    )

    parser.add_argument('port', nargs='?', help='COM port to monitor (e.g., COM3)')
    parser.add_argument('--baud', '-b', type=int, default=115200,
                        help='Baud rate (default: 115200)')
    parser.add_argument('--log', '-l', type=str, default=None,
                        help='Log file path (optional)')
    parser.add_argument('--list', action='store_true',
                        help='List available COM ports and exit')

    args = parser.parse_args()

    if args.list:
        list_ports()
        return

    if not args.port:
        parser.print_help()
        print("\nError: COM port is required (or use --list to see available ports)")
        sys.exit(1)

    # Auto-generate log filename if not specified
    if args.log is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        args.log = f"boot_capture_{timestamp}.txt"
        print(f"Auto-generated log file: {args.log}")

    capture_serial(args.port, args.baud, args.log)


if __name__ == "__main__":
    main()
