# Flash the board and start Touchless

This is the procedure for the Freenove ESP32-S3 camera board. The board is a Bluetooth keyboard named **Touchless Keys**. The laptop shows the camera and finds the hand. The gesture decision runs on the ESP32.

On this Windows laptop the UART port is **COM5**. If Device Manager shows a different COM number, use that number everywhere below.

## What is running where

| Step | Where it runs |
| --- | --- |
| Camera picture | ESP32 |
| Hand points | Laptop, in `tools/serial_bridge.py` |
| Gesture model and key decision | ESP32 |
| Bluetooth key | ESP32, as the keyboard **Touchless Keys** |
| TikTok | The focused window on the computer that is paired |

The page at http://127.0.0.1:8733 is only the camera view and the training screen. It does not decide the gesture.

## One-time software setup

The camera bridge needs the `hand-playground` conda environment (Python 3.11, with MediaPipe and OpenCV). Flashing uses the base Miniconda Python, because PlatformIO is installed there. On this PC, `platformio.exe` is blocked by Application Control, so always flash with `python -m platformio`.

```powershell
conda create -n hand-playground python=3.11 -y
conda activate hand-playground
python -m pip install mediapipe==0.10.35 opencv-python numpy pillow pyserial
```

The hand model file must already be in the repo at `assets/hand_landmarker.task`. The bridge loads that file. It does not download it.

## 1. Plug in the board

1. Seat the camera ribbon fully. The metal contacts face the connector.
2. Use the USB-C port labeled **UART**, not the USB/OTG port.
3. Open Device Manager → Ports (COM & LPT).
4. Find `USB-Enhanced-SERIAL CH343`. Note the COM number. This laptop uses **COM5**.

If no COM port appears, the cable is on the wrong USB-C port or the ribbon is unplugged.

## 2. Flash the firmware

Only one program can use the COM port. Close any running `serial_bridge.py` before flashing. If a flash says the port is busy, a bridge is still open.

From the `firmware` folder:

```powershell
cd C:\Users\Catrina\Desktop\ECE209AS\Final-Project\touchless-gesture-controller\firmware
& "C:\Users\Catrina\miniconda3\python.exe" -m platformio run -e freenove_esp32s3_uart -t upload --upload-port COM5
```

Wait until the log says `SUCCESS` and `Hard resetting via RTS pin`. The first flash after a clean build takes about a minute. Do not use the `hand-playground` environment for this command. That environment does not have PlatformIO.

The environment name `freenove_esp32s3_uart` is the CH343 serial port. Use `freenove_esp32s3_usb` only if the board is plugged into the native USB-C port instead.

## 3. Start the page and the camera bridge

Open two PowerShell windows. Leave both running.

Window A, the page:

```powershell
cd C:\Users\Catrina\Desktop\ECE209AS\Final-Project\touchless-gesture-controller
conda activate hand-playground
python -m http.server 8733 --directory dashboard
```

Window B, the board:

```powershell
cd C:\Users\Catrina\Desktop\ECE209AS\Final-Project\touchless-gesture-controller
conda activate hand-playground
python tools/serial_bridge.py COM5
```

The bridge is ready when MediaPipe finishes loading and the page says **Board connected on COM5**. The bridge serves http://127.0.0.1:8765 for the page. You do not open that address yourself.

Then open:

http://127.0.0.1:8733

You should see the live camera on the left and the pose list on the right. Refresh the page if it still says it is looking for the board.

## 4. Pair Touchless Keys

The board advertises a Bluetooth keyboard. Pairing is separate from the USB cable. The USB cable is only for the camera and flashing. Keys go out over Bluetooth.

### Windows

1. Open Settings → Bluetooth & devices → Add device → Bluetooth.
2. Select **Touchless Keys**.
3. Leave it connected. If Windows shows it as a keyboard, that is correct.
4. After a flash or a reset, Windows often drops the link. Open Bluetooth settings and connect **Touchless Keys** again.

### Mac

1. Open System Settings → Bluetooth.
2. Select **Touchless Keys**.
3. If Keyboard Setup Assistant appears, you can close it. The board is already a keyboard.
4. A Mac and a Windows PC cannot hold this Bluetooth link at the same time. Disconnect it on one computer before pairing the other.

The board does not open TikTok. It only types into whichever window is in front.

## 5. Try it on TikTok

1. Open TikTok in a browser on the same computer that is paired to **Touchless Keys**.
2. Click the video once so that window is focused. Keys are ignored when TikTok is in the background.
3. Hold one pose, then drop your hand before repeating it. A pose sends one key, then waits until the hand goes away.

| Pose | How to hold it | Key | TikTok |
| --- | --- | --- | --- |
| Index up | Only the index finger up. A peace sign does not count. | Up arrow | Next video |
| Index down | Only the index finger down | Down arrow | Previous video |
| Thumbs up | Thumb up, other fingers closed | L | Like |
| Open palm | Fingers spread and thumb out. Four fingers held together do not count. | Space | Play or pause |
| Thumb left | Thumb stretched flat to the left, other fingers closed | Left arrow | Seek back |
| Thumb right | Thumb stretched flat to the right, other fingers closed | Right arrow | Seek forward |

A closed fist is not a command. It should not come up as thumb left or thumb right. Phone TikTok does not use these keys. YouTube on a computer treats Up and Down as volume and L as seek.

## 6. Flash again later

Stop the bridge (close that PowerShell window, or end the `serial_bridge.py` process), then run the same upload command from the `firmware` folder. Start the bridge again afterward and refresh the page. Pair **Touchless Keys** again if the keyboard disconnected during the reset.

To rebuild the landmark weights before flashing:

```powershell
cd C:\Users\Catrina\Desktop\ECE209AS\Final-Project\touchless-gesture-controller
conda activate hand-playground
python model/training/train_landmarks.py
cd firmware
& "C:\Users\Catrina\miniconda3\python.exe" -m platformio run -e freenove_esp32s3_uart -t upload --upload-port COM5
```

## If something fails

| What you see | What to do |
| --- | --- |
| No COM port | Move the cable to the UART USB-C port |
| Flash says the port is busy | Close `serial_bridge.py`, then flash again |
| `No module named platformio` | Flash with `C:\Users\Catrina\miniconda3\python.exe -m platformio`, not the conda env |
| Page says it is looking for the board | Start the bridge, and use the COM port from Device Manager |
| Picture is frozen or missing | Restart the bridge and refresh http://127.0.0.1:8733 |
| `No module named mediapipe` | Run the bridge with `conda activate hand-playground` |
| Pose is right, TikTok does not move | Connect **Touchless Keys**, then click the TikTok window |
| Bluetooth will not reconnect | Remove **Touchless Keys** in Bluetooth settings and pair it again |
| Another computer already paired | Disconnect **Touchless Keys** there first. Only one computer can hold the link |
