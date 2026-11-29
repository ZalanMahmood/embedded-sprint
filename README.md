# Embedded Sprint — STM32 BME280 sensor project

Bare-metal firmware for an STM32 NUCLEO-F446RE that reads temperature, pressure, and humidity from a BME280 sensor over I2C and prints the readings over UART once a second, while toggling the on-board LED.

This is the first, simple version of the project: no RTOS, one main loop. A FreeRTOS version of the same project is planned next, and will be documented in this same README when it is built — see [Project status and roadmap](#project-status-and-roadmap).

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

## How it works

The BME280 does not output °C directly. It outputs raw counts, and each chip carries its own calibration values. Real readings come from putting the raw counts and the calibration values through the compensation formulas in the datasheet.

1. **Chip ID check (first test, before the readings were added)** — read register `0xD0` at address `0x76` with `HAL_I2C_Mem_Read`. A BME280 returns `0x60`. Address `0x77` should fail, because SDO is grounded.
2. **Calibration** — read the `dig_T*`, `dig_P*`, and `dig_H*` values once, from registers `0x88`–`0xA1` and `0xE1`–`0xE7`.
3. **Sensor setup** — write `ctrl_hum` (`0xF2`) = `0x01` first, then `ctrl_meas` (`0xF4`) = `0x27` for oversampling ×1 and normal mode, and `config` (`0xF5`) = `0x00`. Humidity must be written before measurement, or it does not take effect.
4. **Main loop** — read 8 raw bytes from register `0xF7`, split them into the pressure, temperature, and humidity raw values, run the three Bosch float compensation functions, print the result over UART, and toggle the LED.
5. **LED** — driven directly through the GPIO register, not the HAL toggle function: `GPIOA->BSRR = (1u << 5)` turns LD2 on and `GPIOA->BSRR = (1u << 21)` turns it off, 500 ms each.

The application code lives in `main.c`, in the CubeMX `USER CODE` sections, in the project folder `nucleo-blink`.

## Tools

| Tool | Version / setting |
| --- | --- |
| STM32CubeMX | 6.19.0, project `nucleo-blink`, CMake toolchain |
| Build | CMake 4.4.0, Arm GNU Toolchain 14.3.rel1, VS Code |
| I2C1 | 100 kHz, 7-bit addressing, PB8 / PB9 |
| USART2 | 115200 baud, 8 data bits, no parity, 1 stop bit (8N1), COM3 |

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

## Notes and limitations

- `%.2f` prints blank with the nano printf library in this build. Values are therefore converted to integer hundredths and printed with `%d.%02d` instead — for example, 2751 is printed as `27.51`.
- Error handling is basic in this version. A sensor-disconnect test is still to do.

## Skills demonstrated

- STM32 bring-up: first LED blink (23 November 2026), UART output (25 November 2026), and direct register GPIO with `BSRR`
- C fundamentals applied in firmware: pointers and buffers, structs, `#define`, and bit masks
- I2C with the STM32 HAL: `HAL_I2C_Mem_Read` and `HAL_I2C_Mem_Write`, device addressing, and register reads
- Reading a datasheet workflow: calibration registers, control registers, raw data registers, and compensation formulas
- UART logging and debugging from a serial terminal, and building and flashing with CubeMX, CMake, and the Arm GNU Toolchain
- Git and GitHub for the project code and this documentation

## Project status and roadmap

This README documents the project in the order it was built.

| Stage | Status |
| --- | --- |
| Week 1 — C revision and Git / GitHub set-up | Done |
| Week 2 — Nucleo bring-up: blink, UART, register GPIO | Done |
| BME280 — chip ID check and live temperature, pressure, and humidity | Done |
| Test and document the bare-metal version | This README — sensor-disconnect test still to do |
| FreeRTOS version | Next |

### Next: the FreeRTOS version

The sensor, readings, and UART output stay the same. What changes is the structure:

- One task reads the BME280
- One task prints the readings over UART
- A queue passes the readings between the two tasks

That section will be added here when the FreeRTOS version is working, so the repo shows the progression from a simple bare-metal loop to the same application running on an RTOS.
