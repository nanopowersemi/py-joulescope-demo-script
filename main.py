import sys
import time
from PyQt5 import QtCore
from PyQt5.QtWidgets import QApplication
from graphics import ImageManipulator
import joulescope
import numpy as np


# Scan for and require one connected Joulescope device
with joulescope.scan_require_one(config='auto') as js:
    for i in range(0,10):
        # Read 0.1 seconds of contiguous data
        data = js.read(contiguous_duration=0.025, )
        
        # Calculate the mean current and voltage
        #current, voltage = np.mean(data, axis=0, dtype=np.float64)
        
        # Print the results
        print(f'{current} A, {voltage} V')

timer = QtCore.QTimer()
time = QtCore.QTime(0, 0, 0)

index = 0

def timer_event():
    global index
    actual_value = list_dummy_values[index]
    print("Amp value %f" % actual_value)
    window.set_amp_value(actual_value)
    index += 1
    index %= len(list_dummy_values)

timer.timeout.connect(timer_event)

list_dummy_values = [0.0, 1.1, 32.2, 5.5, 10.0, 12.0, 66.0, 100.0, 2.0, 1000]

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ImageManipulator()
    window.show()
    timer.start(500)
    sys.exit(app.exec_())