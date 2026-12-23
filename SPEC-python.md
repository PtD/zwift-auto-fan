# Objective

Building a Python application that takes screen captures from Zwift, recognizes the current wattage and controls a fan via Bluetooth


# Platform

The Python application is running on Windows 11. Python 3.9 is installed on the machine, and Python 3.12 is available in d:\softdev\python3.12 (use it to create the venv).

# Configuration constants
- FTP power setting (default is 240)
- Bluetooth device name (default is ZwiftFan)
- BLE GATT service UUID and characteristic UUID of the fan (no default; user fills them in)
- Zwift window title (default is Zwift)

 
# Mode Of Operation

- The Python application is going to take screenshots of the Zwift window every 5 seconds
- It is going to put the scan through OpenCV recognition to figure out what the current wattage is
- It is going to do an average of the last 5 wattages and take the following actions:
	- if wattage is below 0.3 \* FTP send text '0' to the bluetooth device
	- if wattage is between 0.3 \* FTP and 0.9 \* FTP send text '1' to the bluetooth device
	- if wattage is between 0.9 \* FTP and 1.3 \* FTP, send text '2' to the bluetooth device
	- if wattage is above 1.3 \* FTP, send text '3' to the bluetooth device
- If the fan is off, turn it on only after there has been activity over 0.3 \* FTP for at least 10 seconds. When this starts the fan, fill the idle readings in the history with the latest value read (0, 0, 0, v1, v2 becomes v2, v2, v2, v1, v2)
- When the power is such that the fan should be turned off, keep it running for another 15 seconds. Any activity (power > 0) cancels this 15 second stop timer


# OpenCV training

There are two modes in which Zwift displays the power data: "Free ride" and "ERG". In "Free ride" mode, 
the power is displayed in the upper left corner with large white letters with a small "W" suffix. 
In "ERG" mode it is displayed in the upper middle with even bigger white letters, followed by a small "W".
You can find training data in opencv-training folder:
- the files with names z<number>.png are in "Free ride" mode
- the files with names like zz<number>.png are in "ERG" mode
- the files with names like n-z<number>.png are negatives for "Free ride" mode
- the files with names like nn-z<number>.png are negatives for "ERG" mode

# Clarifications

- Capture: find the window whose title is "Zwift" (pywin32) and capture it with mss. Regions of interest are expressed relative to window size (training screenshots are ~1920x1080 windows).
- Bluetooth: BLE using the bleak library. Find the device by name, connect and write the ASCII character to the configured GATT characteristic. Reconnect if the connection is lost.
- Digit recognition: train a classifier (e.g. kNN/SVM in OpenCV) on digits segmented from the training images (threshold white text, crop region per mode, segment digits, ignore the small "W" suffix). Ground-truth wattage for each training image is read from the image itself and stored in a labels file in ./python. The app tries both the Free ride and ERG regions; the negatives are used to reject frames with no power display.
- Unrecognized wattage (menu screen, window hidden, no match): count the sample as 0 watts in the rolling average.
- A command is sent to the fan every cycle (every 5 seconds), not only on level change.
- Boundaries: below 0.3 * FTP -> '0'; up to 0.9 * FTP -> '1'; up to 1.3 * FTP -> '2'; above -> '3'.
- Packages: any packages necessary may be installed into the venv (expected: opencv-python, numpy, mss, pywin32, bleak, plus e.g. scikit-learn if useful). Nothing is installed outside the venv.

# Restrictions

- The python application should go into ./python directory
- Do not install any software except set python venv it ./python directory
