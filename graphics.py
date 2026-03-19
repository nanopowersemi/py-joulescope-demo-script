from PyQt6.QtWidgets import QApplication, QMainWindow, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QVBoxLayout, QWidget, QSlider, QGraphicsSimpleTextItem, QPushButton
from PyQt6.QtGui import QPixmap, QColor, QPainter, QFont, QCloseEvent
from PyQt6.QtCore import Qt, QObject, QPointF
from PyQt6.QtCore import pyqtSignal as Signal, pyqtSlot as Slot
from PyQt6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis, QCategoryAxis
import math

graph_num_samples = 1000

class Receiver(QObject):
    
    def __init__(self):
        super().__init__()

    def setWidgetRef(self, ref):
        self._widget = ref

    @Slot(float)
    def setAvgValue(self, value):
        self._widget._onSetAmpValue(value)
        #print(f"Value updated to: {value}")

class Sender(QObject):
    avgValueSignal = Signal(float)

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

        self.receiver = Receiver()
        self.receiver.setWidgetRef(self)
        self.sender_obj = Sender()
        self.xval = 0.2
        self.i_avg = 0
        self.i_avg_accumulator = 0
        self.yval_max = 0
        self.yval_min = 1000
        
        self.setWindowTitle("Image App")
        self.resize(720, 1100)

        # Scene and View setup
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        
        # Connect the signal
        self.sender_obj.avgValueSignal.connect(self.receiver.setAvgValue)

        # Load and add image
        self.pixmap = QPixmap("background2.png") # Path to your image
        self.pixmap2 = QPixmap("pointer.png")
        self.pixmap3 = QPixmap("pointer2.png")
        self.item = QGraphicsPixmapItem(self.pixmap)
        self.item2 = QGraphicsPixmapItem(self.pixmap2)
        self.item3 = QGraphicsPixmapItem(self.pixmap3)
        #self.item.setFlag(QGraphicsPixmapItem.ItemIsMovable) # Allows dragging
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

        ## Create Line Chart
        # 1. Create a QLineSeries instance
        self.data = []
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
        self.axis_x.setRange(0, graph_num_samples)
        self.axis_y.append("1 nA", 0.5)
        self.axis_y.append("10 nA", 1.5)
        self.axis_y.append("100 nA", 2.5)
        self.axis_y.append("1 μA", 3.5)
        self.axis_y.append("10 μA", 4.5)
        self.axis_y.append("100 μA", 5.5)
        self.axis_y.append("1 mA", 6.5)
        self.axis_y.append("10 mA", 7.5)
        self.axis_y.append("100 mA", 8.5)
        self.axis_y.append("1 A", 9.5)
        self.axis_y.setTruncateLabels(False)
        self.axis_y.setRange(3, 10)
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

        layout = QVBoxLayout()
        layout.addWidget(self.view)
        layout.addWidget(self.button_reset)
        self.setLayout(layout)

    def setAmpValue(self, value):
        self.sender_obj.avgValueSignal.emit(value)

    def onButtonReset(self):
        self.data.clear()
        self.i_avg_accumulator = 0
        self.yval_max = 0
        self.yval_min = 1000

    def closeEvent(self, event: QCloseEvent):
        self.time_to_exit = True

    def isTimeToExit(self):
        return self.time_to_exit
    
    def _onSetAmpValue(self, value):
        # Cap values to 1nA minimum
        if value < 0.000000001:
            value = 0.000000001

        self.i_avg_accumulator += value
        self.data.append(value)

        if len(self.data) > graph_num_samples:
            last_val = self.data.pop(0)
            self.i_avg_accumulator -= last_val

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

        self.text_amp_avg_value.setText(floatToCurrent(self.i_avg))
        self.text_amp_avg_value.setX(320 - self.text_amp_avg_value.boundingRect().width()/2)
            
        # Efficient update without clearing
        if logvalue > self.yval_max:
            self.yval_max = logvalue
        if logvalue < self.yval_min:
            self.yval_min = logvalue
        
        new_points = [QPointF(i, math.log10(val) + 9) for i, val in enumerate(self.data)]
        self.data_series.replace(new_points) 
        self.axis_y.setRange(self.yval_min - 0.5, self.yval_max + 0.5)
        self.update()
