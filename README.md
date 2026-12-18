# Embedded Sprint — STM32 BME280 sensor project

Firmware for an STM32 NUCLEO-F446RE that reads temperature, pressure, and humidity from a BME280 sensor over I2C and prints the readings over UART once a second, while toggling the on-board LED.

The project was built in two versions, in this order: first a simple bare-metal version, one main loop, no RTOS, then the same application running on FreeRTOS, with the sensor reading and the UART printing split into two tasks.

Repository: [github.com/ZalanMahmood/embedded-sprint](https://github.com/ZalanMahmood/embedded-sprint)

## What it does

- Checks the sensor is present and is a real BME280
- Reads the sensor's factory calibration values once at start-up
- Puts the sensor in normal mode so it keeps measuring on its own
- Reads temperature, pressure, and humidity about once a second
- Converts the raw readings to °C, hPa, and % using the Bosch compensation formulas from the BME280 datasheet
- Prints the readings over UART and toggles LED LD2 each cycle

Example output, COM3 at 115200 baud:

```text
T: 27.51 C  P: 992.58 hPa  H: 16.77 %
T: 27.52 C  P: 992.58 hPa  H: 16.78 %
T: 27.53 C  P: 992.60 hPa  H: 16.79 %
```

## Hardware

| Item | Detail |
| --- | --- |
| Board | STM32 NUCLEO-F446RE (genuine) |
| Sensor | BME280 on an HW-611 board |
| Connection | Sensor and board connected through male-to-female wires |
| Computer | Windows 11, VS Code |

### Wiring

I2C1 is configured in STM32CubeMX on PB8 / PB9, not the CubeMX default of PB6 / PB7, because PB8 and PB9 are brought out on the Arduino header as D15 and D14.

| BME280 (HW-611) | NUCLEO-F446RE | Notes |
| --- | --- | --- |
| VCC | 3.3 V | The HW-611 board has no voltage regulator, so the sensor was powered from 3.3 V |
| GND | GND |  |
| SCL | PB8 — D15 | I2C1_SCL |
| SDA | PB9 — D14 | I2C1_SDA |
| CSB | Not connected | Pulled high on the board, which selects I2C mode |
| SDO | GND | Sets the I2C address to 0x76 |

## How it works — bare-metal version

The BME280 does not output °C directly. It outputs raw counts, and each chip carries its own calibration values. Real readings come from putting the raw counts and the calibration values through the compensation formulas in the datasheet.

1. **Chip ID check (first test, before the readings were added)** — read register `0xD0` at address `0x76` with `HAL_I2C_Mem_Read`. A BME280 returns `0x60`. Address `0x77` should fail, because SDO is grounded.
2. **Calibration** — read the `dig_T*`, `dig_P*`, and `dig_H*` values once, from registers `0x88`–`0xA1` and `0xE1`–`0xE7`.
3. **Sensor setup** — write `ctrl_hum` (`0xF2`) = `0x01` first, then `ctrl_meas` (`0xF4`) = `0x27` for oversampling ×1 and normal mode, and `config` (`0xF5`) = `0x00`. Humidity must be written before measurement, or it does not take effect.
4. **Main loop** — read 8 raw bytes from register `0xF7`, split them into the pressure, temperature, and humidity raw values, run the three Bosch float compensation functions, print the result over UART, and toggle the LED.
5. **LED** — driven directly through the GPIO register, not the HAL toggle function: `GPIOA->BSRR = (1u << 5)` turns LD2 on and `GPIOA->BSRR = (1u << 21)` turns it off, 500 ms each.

The bare-metal code is in the project folder `nucleo-blink-baremetal`, in `main.c`, in the CubeMX `USER CODE` sections. The FreeRTOS code is in `nucleo-blink`. Both build with exit code 0. The bare-metal build uses RAM 3,432 B and FLASH 21,448 B, against RAM 21,056 B and FLASH 33,212 B for the FreeRTOS build.

## How it works — FreeRTOS version

The sensor, the readings, and the UART output stay the same. What changes is the structure: the single main loop is replaced by two tasks, with a queue between them.

- **Sensor task** — reads the BME280 every second, runs the same Bosch compensation, and puts the result in the queue as one `SensorReading` (temperature, pressure, humidity). It toggles LD2 and uses `osDelay`, which lets the scheduler run the other task while it waits.
- **UART task** — waits on the queue with `osWaitForever`, so it uses no CPU time until a reading arrives, then takes the reading out and prints it over UART.
- **Queue** — created with `osMessageQueueNew`, holding 5 `SensorReading` items. It is the only link between the two tasks; they never share the reading through a global variable.

FreeRTOS was enabled in STM32CubeMX with interface CMSIS_V2, which is the CMSIS standard layer over FreeRTOS. The HAL timebase was moved to TIM6, because FreeRTOS uses SysTick itself for the scheduler, and the two cannot share the same timer.

After `osKernelStart()`, the scheduler takes over and `main()` does not run again. The tasks run from then on.

The FreeRTOS code is in the project folder `nucleo-blink`.

## Tools

| Tool | Version / setting |
| --- | --- |
| STM32CubeMX | 6.19.0, projects `nucleo-blink` and `nucleo-blink-baremetal`, CMake toolchain |
| Build | CMake 4.4.0, Arm GNU Toolchain 14.3.rel1, VS Code |
| I2C1 | 100 kHz, 7-bit addressing, PB8 / PB9 |
| USART2 | 115200 baud, 8 data bits, no parity, 1 stop bit (8N1), COM3 |
| RTOS | FreeRTOS, CMSIS_V2, HAL timebase TIM6 |
| Python | Python 3.15.2, pyserial 3.5, for the serial test |

## Build, flash, and run

1. Configure the peripherals in STM32CubeMX and generate code, or open the existing project in VS Code.
2. Build with CMake and wait for the build to finish with exit code 0.
3. Convert the ELF file to a binary file:

```powershell
cd C:\Users\zalan\Documents\embedded-sprint\nucleo-blink\build\Debug
arm-none-eabi-objcopy -O binary nucleo-blink.elf nucleo-blink.bin
cd C:\Users\zalan\Documents\embedded-sprint\nucleo-blink
```

4. Copy only `nucleo-blink.bin` (about 10 KB) to the `NODE_F446RE` drive.
5. Read the output on COM3:

```powershell
$port = New-Object System.IO.Ports.SerialPort COM3,115200,None,8,One
$port.Open()
while ($true) { if ($port.BytesToRead -gt 0) { Write-Host -NoNewline $port.ReadExisting() } Start-Sleep -Milliseconds 100 }
```

The bare-metal version builds and flashes the same way from `nucleo-blink-baremetal`, with the same output format on COM3.

## Test results — 26 November 2026

### Chip ID test

```text
76: ID 0x60 status 0
77: ID 0x00 status 1
```

Address `0x76` returned chip ID `0x60` with status 0 (OK), confirming the device is a BME280 and not a BMP280. Address `0x77` returned status 1 (error), as expected with SDO grounded.

### Live readings

Room readings at rest were about 27.5 °C, 992.6 hPa, and 17% humidity.

Holding the sensor and breathing on it pushed the readings to about 31 °C and 40% humidity, and they then fell back down. That rise and fall shows the sensor is measuring live changes, not printing fixed numbers.

## Test results — 29 November 2026, FreeRTOS version

```text
T: 25.74 C  P: 992.99 hPa  H: 33.25 %
T: 25.74 C  P: 992.99 hPa  H: 33.26 %
T: 25.73 C  P: 993.03 hPa  H: 33.27 %
```

The readings are the same format as the bare-metal version, which is the point — the output did not change, only the structure behind it did. Humidity was about 33%, up from 17% on 26 November, after the humidifier had been running.

Because the output looks identical, the FreeRTOS build was checked with a temporary marker: during testing, the UART task printed `FreeRTOS BME280 running` after every 5 readings, then the marker was removed, back to clean readings only. That marker only exists in the FreeRTOS code, so seeing it proved the new program was running, not the old one.

### Sensor-disconnect test — 29 November 2026

Unplugging a sensor wire while the program was running froze the readings at the last good value (`T: 26.70 C  P: 992.41 hPa  H: 38.95 %`), repeated with no error message. Plugging the wire back in properly did not recover the readings — they froze again at a wrong value (`T: 22.85 C  P: 750.69 hPa  H: 72.04 %`). Live readings only returned after pressing the reset button on the board.

## Python serial test — 1 December 2026

A small Python script, `serial_test.py` in the repository root, checks the readings automatically instead of reading them by eye. It opens COM3 at 115200 baud, reads 10 lines, pulls the temperature, pressure, and humidity numbers out of each line, and checks them against sensible ranges: temperature 15–35 °C, pressure 900–1050 hPa, humidity 0–100%. Each line gets PASS or FAIL, the script prints a summary at the end, and saves the results to `test_results.txt`.

```powershell
pip install pyserial
python serial_test.py
```

```text
T: 24.75 C  P: 1005.95 hPa  H: 26.04 % PASS
T: 24.76 C  P: 1006.02 hPa  H: 26.04 % PASS
T: 24.75 C  P: 1005.98 hPa  H: 26.05 % PASS
Done
10 passed, 0 failed
```

Test run on 1 December 2026: 10 passed, 0 failed. Temperature about 24.75 °C, pressure about 1006 hPa, humidity about 26%.

## KiCad carrier board

KiCad 10.0.8 project `bme280-carrier`, a carrier board for the HW-611 BME280 module.

- 6-pin socket for the HW-611 module, 4-pin header to the Nucleo (3.3 V, GND, SCL, SDA)
- 100 nF decoupling capacitor across 3.3 V and GND, 4.7 kΩ pull-up resistors on SCL and SDA
- SDO to GND for I2C address 0x76, CSB to 3.3 V for I2C mode
- Board 35 x 22.5 mm, 2-layer
- Schematic ERC 0 errors, PCB DRC 0 violations, 0 unconnected, 0 errors, 0 warnings
- SCL and SDA routed as parallel tracks on F.Cu, +3V3 from J1 pin 1 to pin 5 run on B.Cu to go under the GND track

## Notes and limitations

- `%.2f` prints blank with the nano printf library in this build. Values are therefore converted to integer hundredths and printed with `%d.%02d` instead — for example, 2751 is printed as `27.51`.
- Error handling is basic in this version. The sensor-disconnect test above shows the program does not detect a disconnect, does not print an error, and does not recover on its own — it needs a board reset.

## Skills demonstrated

- STM32 bring-up: first LED blink (23 November 2026), UART output (25 November 2026), and direct register GPIO with `BSRR`
- C fundamentals applied in firmware: pointers and buffers, structs, `#define`, and bit masks
- I2C with the STM32 HAL: `HAL_I2C_Mem_Read` and `HAL_I2C_Mem_Write`, device addressing, and register reads
- Reading a datasheet workflow: calibration registers, control registers, raw data registers, and compensation formulas
- UART logging and debugging from a serial terminal, and building and flashing with CubeMX, CMake, and the Arm GNU Toolchain
- FreeRTOS: two tasks, a queue, `osDelay` vs `HAL_Delay`, and the CMSIS_V2 interface, with the HAL timebase moved to TIM6
- Python serial testing: reading COM3 with pyserial, parsing the readings, and checking them against ranges with a PASS/FAIL summary
- Git and GitHub for the project code and this documentation

## Project status and roadmap

This README documents the project in the order it was built.

| Stage | Status |
| --- | --- |
| C revision and Git / GitHub set-up | Done |
| Nucleo bring-up: blink, UART, register GPIO | Done |
| BME280 — chip ID check and live temperature, pressure, and humidity | Done |
| Test and document the bare-metal version | Done — 29 November 2026 |
| FreeRTOS version | Done — 29 November 2026 |
| Sensor-disconnect test | Done — 29 November 2026, no recovery without a board reset |
| Python serial test | Done — 1 December 2026, 10 passed, 0 failed |
| KiCad | Done — 3 December 2026, 35 x 22.5 mm, DRC clean |
| Bare-metal folder | Done — 3 December 2026, builds clean, RAM 3,432 B, FLASH 21,448 B |

## KiCad Carrier PCB

Two-layer carrier PCB designed in KiCad for the STM32 NUCLEO-F446RE and BME280 sensor system. The board provides the I2C connection between the Nucleo and the BME280, with 4.7 kΩ pull-up resistors on SCL and SDA and a 100 nF decoupling capacitor on the 3.3 V supply. Schematic ERC and PCB DRC checks passed with 0 errors.

### Board, 3D view
![KiCad carrier PCB, 3D top view](docs/images/board-3d.png)

### PCB layout

![KiCad carrier PCB layout](docs/images/pcb-layout.png)

### Schematic

![KiCad carrier PCB schematic](docs/images/schematic.png)

Components: J1 1x06 socket for the HW-611 BME280 module, J2 1x04 pin header to the Nucleo, R1 and R2 4.7 kΩ I2C pull-ups, C1 100 nF decoupling capacitor.