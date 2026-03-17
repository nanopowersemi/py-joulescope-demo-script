from PyQt5.QtWidgets import QApplication, QMainWindow, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QVBoxLayout, QWidget, QSlider, QGraphicsSimpleTextItem
from PyQt5.QtGui import QPixmap, QTransform, QColor, QBrush, QPainter, QFont
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtChart import QChart, QChartView, QLineSeries, QValueAxis

class ImageManipulator(QWidget):
    def __init__(self):
        super().__init__()
        
        self.xval = 0.2
        
        self.setWindowTitle("Image App")
        self.resize(800, 1000)

        # Scene and View setup
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        
        # Load and add image
        self.pixmap = QPixmap("background.png") # Path to your image
        self.pixmap2 = QPixmap("pointer.png")
        self.item = QGraphicsPixmapItem(self.pixmap)
        self.item2 = QGraphicsPixmapItem(self.pixmap2)
        #self.item.setFlag(QGraphicsPixmapItem.ItemIsMovable) # Allows dragging
        self.item.setTransformOriginPoint(self.item.boundingRect().center()) # Set origin to center
        self.item2.setTransformOriginPoint(64, 448) # Set origin to center
        self.item2.setScale(0.65)
        self.item.setPos(0, 0)
        self.item2.setPos(256, -128)
        self.scene.addItem(self.item)
        self.scene.addItem(self.item2)

        # Create a QGraphicsSimpleTextItem for showing the instant current value
        self.text_amp_value = QGraphicsSimpleTextItem("---")
        self.text_amp_value.setPos(256, 400)  # Position in scene coordinates
        label_font = QFont("Arial", 16, QFont.Bold)
        self.text_amp_value.setFont(label_font)
        self.scene.addItem(self.text_amp_value)

        ## Create Line Chart
        # 1. Create a QLineSeries instance
        self.data = []
        self.data_series = QLineSeries()
        self.data_series.append(0, 6)        
        self.data_series.append(0.1, 1)        

        # 2. Create a QChart instance and add the series
        self.avg_chart = QChart()
        self.avg_chart.addSeries(self.data_series)
        #self.avg_chart.setTitle("Simple Line Chart Example")
        self.avg_chart.legend().hide() # Hide the legend

        # 3. Create axes
        self.axis_x = QValueAxis()
        self.avg_chart.addAxis(self.axis_x, Qt.AlignBottom)
        self.axis_y = QValueAxis()
        self.avg_chart.addAxis(self.axis_y, Qt.AlignLeft)
        self.axis_x.setRange(0, 5)
        self.axis_y.setRange(0, 100)
        self.data_series.attachAxis(self.axis_x)
        self.data_series.attachAxis(self.axis_y)

        # Optional: Customize axes range
        # chart.axisY().setRange(0, 10)

        # 4. Create a QChartView to display the chart
        self.avg_chart_view = QChartView(self.avg_chart)
        self.avg_chart_view.resize(640,256)
        self.avg_chart_view.setStyleSheet("background-color: transparent;")
        
        # Optional: Enable anti-aliasing for smoother lines
        self.avg_chart_view.setRenderHint(QPainter.Antialiasing)

        self.avg_chart_proxy = self.scene.addWidget(self.avg_chart_view)
        self.avg_chart_proxy.setPos(0, 560)

        # Slider for rotation
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 360)
        self.slider.valueChanged.connect(self.rotate_image)

        layout = QVBoxLayout()
        layout.addWidget(self.view)
        layout.addWidget(self.slider)
        self.setLayout(layout)

    def rotate_image(self, value):
        self.item2.setRotation(value)

    def set_amp_value(self, value):
        self.item2.setRotation(value)

        self.text_amp_value.setText("%f nA" % value)

        #self.data_series << QPointF(self.xval, value)
        if len(self.data_series) > 20:
            self.data_series.remove(0)
        
        self.data.append(value)

        # Efficient update without clearing
        #new_points = [QPointF(i, val) for i, val in enumerate(self.data)]
        #self.data_series.replace(new_points) 
        self.data_series.append(self.xval, value)
        self.axis_x.setRange(self.xval - 2, self.xval)
        #self.avg_chart_view.update()
        self.xval += 0.1

