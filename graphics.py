from PyQt6.QtWidgets import QApplication, QMainWindow, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QVBoxLayout, QWidget, QGraphicsSimpleTextItem, QPushButton, QFrame
from PyQt6.QtGui import QPixmap, QColor, QBrush, QPainter, QFont, QCloseEvent, QPalette
from PyQt6.QtCore import Qt, QObject, QPointF
from PyQt6.QtCore import pyqtSignal as Signal, pyqtSlot as Slot
from PyQt6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis, QBarCategoryAxis, QCategoryAxis, QAbstractAxis
import math


class Receiver(QObject):
    
    def __init__(self):
        super().__init__()

    def setWidgetRef(self, ref):
        self._widget = ref

    @Slot(float, float)
    def setAvgValue(self, current, voltage):
        self._widget._onSetAmpValue(current, voltage)
        #print(f"Value updated to: {value}")

class Sender(QObject):
    avgValueSignal = Signal(float, float)

dummy_data = [0.0, 0.000000001, 0.000000002, 0.000000005, 
                    0.00000001, 0.00000002, 0.00000005, 
                    0.0000001, 0.0000002, 0.0000005, 
                    0.000001, 0.000002, 0.000005, 
                    0.00001, 0.00002, 0.00005, 
                    0.0001, 0.0002, 0.0005, 0.001, 0.002, 0.005, 
                    0.01, 0.02, 0.05, 
                    0.1, 0.2, 0.5, 1, 2, 5, 10]

def floatToCurrent(fval):
    if fval < 0.000001:
        return f"{fval * 1000000000:.1f} nA"
    elif fval < 0.001:
        return f"{fval * 1000000:.1f} μA"
    elif fval < 1:
        return f"{fval * 1000:.1f} mA"
    else:
        return f"{fval:.2f} A"

class ImageManipulator(QWidget):
    def __init__(self):
        super().__init__()
        
        self.time_to_exit = False

        self.bg_color = "#333333"
        self.graph_num_samples = 2*30*50
        self.receiver = Receiver()
        self.receiver.setWidgetRef(self)
        self.sender_obj = Sender()
        self.xval = 0.2
        self.i_avg = 0
        self.i_avg_accumulator = 0
        self.yval_max = 0
        self.yval_min = 1000
        
        self.setWindowTitle("Joulescope Current Visualizer")
        #self.setStyleSheet("background-color: #777777;")
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(self.bg_color))
        self.setPalette(pal)
        self.resize(720, 1100)

        # Scene and View setup
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setBackgroundBrush(QBrush(QColor(self.bg_color)))
        self.view.setFrameStyle(QFrame.Shape.NoFrame)

        # Connect the signal
        self.sender_obj.avgValueSignal.connect(self.receiver.setAvgValue)

        # Load and add image
        self.pixmap = QPixmap("background2.png") # Path to your image
        self.pixmap2 = QPixmap("pointer.png")
        self.pixmap3 = QPixmap("pointer2.png")
        self.item = QGraphicsPixmapItem(self.pixmap)
        self.item2 = QGraphicsPixmapItem(self.pixmap2)
        self.item3 = QGraphicsPixmapItem(self.pixmap3)
        self.item.setTransformOriginPoint(0,0) # Set origin to center
        self.item.setScale(0.3125)
        self.item.setPos(0, 0)
        self.item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.item2.setTransformOriginPoint(64, 448) # Set origin to center
        self.item2.setScale(0.65)
        self.item2.setPos(256, -128)
        self.item2.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.item3.setTransformOriginPoint(64, 448) # Set origin to center
        self.item3.setScale(0.65)
        self.item3.setPos(256, -128)
        self.item3.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.scene.addItem(self.item)
        self.scene.addItem(self.item2)
        self.scene.addItem(self.item3)

        # Create a QGraphicsSimpleTextItem for showing the instant current value
        self.text_amp_value = QGraphicsSimpleTextItem("---")
        self.text_amp_value.setPos(256, 400)  # Position in scene coordinates
        label_font = QFont("Arial", 16)
        label_font.setBold(True)
        self.text_amp_value.setFont(label_font)
        self.scene.addItem(self.text_amp_value)

        self.text_amp_avg_value = QGraphicsSimpleTextItem("---")
        self.text_amp_avg_value.setPos(256, 430)  # Position in scene coordinates
        label_font = QFont("Arial", 13)
        label_font.setBold(True)
        self.text_amp_avg_value.setFont(label_font)
        self.text_amp_avg_value.setBrush(QColor("red"))
        self.scene.addItem(self.text_amp_avg_value)

        self.text_voltage_value = QGraphicsSimpleTextItem("0 V")
        self.text_voltage_value.setPos(256, 460)  # Position in scene coordinates
        label_font = QFont("Arial", 13)
        self.text_voltage_value.setFont(label_font)
        self.text_voltage_value.setBrush(QColor("black"))
        self.scene.addItem(self.text_voltage_value)
        
        ## Create Line Chart
        # 1. Create a QLineSeries instance
        self.data = []
        self.data_decimated = []
        self.decimate_counter = 0
        self.decimate_avg = 0
        self.decimate_factor = 4
        self.data_series = QLineSeries()

        # 2. Create a QChart instance and add the series
        self.avg_chart = QChart()
        self.avg_chart.addSeries(self.data_series)
        #self.avg_chart.setTitle("Simple Line Chart Example")
        self.avg_chart.legend().hide() # Hide the legend

        # 3. Create axes
        self.axis_x = QValueAxis()
        self.avg_chart.addAxis(self.axis_x, Qt.AlignmentFlag.AlignBottom)
        self.axis_y = QCategoryAxis()
        self.avg_chart.addAxis(self.axis_y, Qt.AlignmentFlag.AlignLeft)
        self.axis_x.setRange(0, 30)
        self.axis_x.setLabelFormat("%i sec")
        label_list = ['1 nA', '2 nA', '5 nA', '10 nA', '20 nA', '50 nA', '100 nA', '200 nA', '500 nA', '1 μA', '2 μA', '5 μA', '10 μA', '20 μA', '50 μA', '100 μA', '200 μA', '500 μA', '1 mA', '2 mA', '5 mA', '10 mA', '20 mA', '50 mA', '100 mA', '200 mA', '500 mA', '1 A', '2 A', '5 A']
        for i in range(0,9):
            self.axis_y.append(label_list[i*3+0], i + 0)
            self.axis_y.append(label_list[i*3+1], i + 0.3)
            self.axis_y.append(label_list[i*3+2], i + 0.7)
        self.axis_y.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
        self.axis_y.setGridLineVisible(True)
        self.axis_y.setTruncateLabels(False)
        self.data_series.attachAxis(self.axis_x)
        self.data_series.attachAxis(self.axis_y)

        # 4. Create a QChartView to display the chart
        self.avg_chart_view = QChartView(self.avg_chart)
        self.avg_chart_view.resize(640,400)
        self.avg_chart_view.setStyleSheet("background-color: transparent;")
        
        # Optional: Enable anti-aliasing for smoother lines
        self.avg_chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)

        self.avg_chart_proxy = self.scene.addWidget(self.avg_chart_view)
        self.avg_chart_proxy.setPos(0, 580)

        self.button_reset = QPushButton("Reset Average")
        self.button_reset.clicked.connect(self.onButtonReset)

        layout_range_buttons = QVBoxLayout()
        layout_range_buttons.setDirection(QVBoxLayout.Direction.LeftToRight)
        self.button_range_2 = QPushButton("5 seconds")
        self.button_range_2.clicked.connect(self.onButtonRange5sec)
        layout_range_buttons.addWidget(self.button_range_2)
        self.button_range_3 = QPushButton("30 seconds")
        self.button_range_3.clicked.connect(self.onButtonRange30sec)
        layout_range_buttons.addWidget(self.button_range_3)
        self.button_range_4 = QPushButton("1 minute")
        self.button_range_4.clicked.connect(self.onButtonRange1minute)
        layout_range_buttons.addWidget(self.button_range_4)
        self.button_range_5 = QPushButton("2 minutes")
        self.button_range_5.clicked.connect(self.onButtonRange2minute)
        layout_range_buttons.addWidget(self.button_range_5)
        self.button_range_6 = QPushButton("5 minutes")
        self.button_range_6.clicked.connect(self.onButtonRange5minute)
        layout_range_buttons.addWidget(self.button_range_6)

        layout = QVBoxLayout()
        layout.addWidget(self.view)
        layout.addLayout(layout_range_buttons)
        layout.addWidget(self.button_reset)
        self.setLayout(layout)

    def setAmpValue(self, current, voltage):
        self.sender_obj.avgValueSignal.emit(current, voltage)

    def onButtonReset(self):
        self.data.clear()
        self.data_decimated.clear()
        self.decimate_avg = 0
        self.decimate_counter = 0
        self.i_avg_accumulator = 0
        self.yval_max = 0
        self.yval_min = 1000
        self.axis_x.setRange(0, self.graph_num_samples / 50 / 2)

    def onButtonRange5sec(self):
        self.graph_num_samples = 5*50*2
        self.decimate_factor = 1
        self.onButtonReset()

    def onButtonRange30sec(self):
        self.graph_num_samples = 30*50*2
        self.decimate_factor = 2
        self.onButtonReset()

    def onButtonRange1minute(self):
        self.graph_num_samples = 60*50*2
        self.decimate_factor = 4
        self.onButtonReset()

    def onButtonRange2minute(self):
        self.graph_num_samples = 2*60*50*2
        self.decimate_factor = 4
        self.onButtonReset()

    def onButtonRange5minute(self):
        self.graph_num_samples = 5*60*50*2
        self.decimate_factor = 8
        self.onButtonReset()

    def closeEvent(self, event: QCloseEvent):
        self.time_to_exit = True

    def isTimeToExit(self):
        return self.time_to_exit
    
    def _onSetAmpValue(self, value, voltage):
        # Cap values to 1nA minimum
        if value < 0.000000001:
            value = 0.000000001

        self.i_avg_accumulator += value
        self.data.append(value)
        self.decimate_counter += 1

        self.decimate_avg += value
        logvaluedecimated = 0
        if self.decimate_counter >= self.decimate_factor:
            self.decimate_counter = 0
            self.data_decimated.append(self.decimate_avg / self.decimate_factor)
            logvaluedecimated = math.log10(self.decimate_avg / self.decimate_factor) + 9
            self.decimate_avg = 0

        if len(self.data) > self.graph_num_samples:
            last_val = self.data.pop(0)
            self.i_avg_accumulator -= last_val

        if len(self.data_decimated) > (self.graph_num_samples / 4):
            self.data_decimated.pop(0)

        logvalue = math.log10(value) + 9

        # Set dials
        if value > 0:
            # Calculate average
            self.i_avg = self.i_avg_accumulator / len(self.data)

            rotval = - 135 + logvalue*(270/9)
            rotvalavg = - 135 + (math.log10(self.i_avg) + 9)*(270/9)
            self.item2.setRotation(rotval)
            self.item3.setRotation(rotvalavg)

        # Update text boxes
        self.text_amp_value.setText(floatToCurrent(value))
        self.text_amp_value.setX(320 - self.text_amp_value.boundingRect().width()/2)

        self.text_amp_avg_value.setText("Average: " + floatToCurrent(self.i_avg))
        self.text_amp_avg_value.setX(320 - self.text_amp_avg_value.boundingRect().width()/2)

        self.text_voltage_value.setText(f"{voltage:.2f} V")
        self.text_voltage_value.setX(320 - self.text_voltage_value.boundingRect().width()/2)

        if self.decimate_counter == 0:
            # Efficient update without clearing
            if logvaluedecimated > self.yval_max:
                self.yval_max = logvaluedecimated
            if logvaluedecimated < self.yval_min:
                self.yval_min = logvaluedecimated
            new_points = [QPointF(i/50*2, math.log10(val) + 9) for i, val in enumerate(self.data_decimated)]
            self.data_series.replace(new_points) 
            self.axis_y.setRange(self.yval_min - 0.5, self.yval_max + 0.5)
            self.update()
