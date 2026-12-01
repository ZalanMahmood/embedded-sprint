import serial
import time

# Open the Nucleo on COM3 at 115200 baud.
# timeout=1 means readline() gives up after 1 second
# instead of waiting forever.
ser = serial.Serial('COM3', 115200, timeout=1)

# Wait 2 seconds after opening, so the board settles
# and we skip the first half line.
time.sleep(2)

# Counters for the summary at the end.
passed = 0
failed = 0

# Open test_results.txt for writing ('w').
# 'with' closes the file automatically when we are done.
with open('test_results.txt', 'w') as log:
    # Read 10 lines, one per second from the board.
    for _ in range(10):
        # Read one line, turn bytes into text,
        # and strip the \r\n at the end.
        line = ser.readline().decode(errors='ignore').strip()

        # Skip empty lines, e.g. when readline() timed out.
        if not line:
            continue

        # Split the line at spaces:
        # ['T:', '24.75', 'C', 'P:', '1005.95', 'hPa', 'H:', '26.04', '%']
        # parts[1] = temperature, parts[4] = pressure, parts[7] = humidity.
        parts = line.split()
        temp = float(parts[1])
        press = float(parts[4])
        hum = float(parts[7])

        # Check the readings are in a sensible range.
        # Temp 15-35 C, pressure 900-1050 hPa, humidity 0-100 %.
        ok = 15 <= temp <= 35 and 900 <= press <= 1050 and 0 <= hum <= 100

        if ok:
            result = "PASS"
            passed = passed + 1
        else:
            result = "FAIL"
            failed = failed + 1

        # Show the reading and the result, and save both to the log file.
        print(line, result)
        log.write(line + " " + result + "\n")

# Close the serial port, so the next run can open COM3 again.
ser.close()

print("Done")
print(passed, "passed,", failed, "failed")