# Compile-time size

Measured by `pio run` on this computer. This is not a measurement from a running board, and it is not power.

| Environment | Internal RAM | Flash (of the 4 MB app partition) |
| --- | --- | --- |
| `freenove_esp32s3_uart` | 85,388 bytes (26.1%) | 1,027,245 bytes (24.5%) |
| `freenove_esp32s3_usb` | (rebuild to refresh) | (rebuild to refresh) |

Last measured from a successful `pio run -e freenove_esp32s3_uart` link step. Re-copy after each flash if the report needs the newest numbers.

The image is built for 8 MB flash with octal PSRAM (`qio_opi`). PlatformIO's board title still says "No PSRAM" because that is the name of the generic ESP32-S3 board entry. The linked SDK is the PSRAM one.

Free heap, free PSRAM, and sketch size while the camera and Bluetooth are running still have to be read from the board's status JSON after you flash it.
