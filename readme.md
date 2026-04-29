# Joulescope Display Script

## Introduction
This script will show the current and average current consumption of a connected JouleScope device, and can be used to visualize the current consumption of a connected nPZero based system. 
The GUI will highlight the nanoAmp range (in blue) and is intended for use with demos that run an average of less 1uA (arguably the requirement for a nanoAmp system). 

## Install dependencies
The script is based on Python3, which needs to be installed based on the system:

1) Install Python3 for your operating system

2) Ensure the pip package manager is installed for Python3

3) Ensure python and pip can be called from the command line. Might need environment variable setup on Windows.

4) Store the files of this script in a local folder on the PC

5) From this folder, install the necessary Python libraries using pip:
    *pip install -r requirements.txt*

## Running the script

1) Connect the JouleScope and run the script:
   *python main.py*

## TODO

- Allow pausing of the chart
- Show current and time when mouseover chart
- Power/Current toggle
- Improved scaling of GUI, support for wide aspect ratio
- Add CR2032 battery life dial

## TODO - Completed
- Remove 1 second button selector
- Remove decimation for short time windows
- Fix auto scaling issue with decimation
- Fix lines in chart, make 1uA line match 1uA number
- Add seconds to X axis in the graph
- Show voltage in the graph