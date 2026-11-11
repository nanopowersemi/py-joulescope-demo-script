from PyQt6.QtWidgets import QApplication, QMainWindow, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QVBoxLayout, QHBoxLayout, QWidget, QGraphicsSimpleTextItem, QPushButton, QFrame, QLabel, QSizePolicy
from PyQt6.QtGui import QPixmap, QColor, QBrush, QPainter, QFont, QCloseEvent, QPalette, QPen
from PyQt6.QtCore import Qt, QObject, QPointF, QRectF
from PyQt6.QtCore import pyqtSignal as Signal, pyqtSlot as Slot
from PyQt6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis, QBarCategoryAxis, QCategoryAxis, QAbstractAxis
import math

# Rate at which main.py delivers statistics (setAmpValue calls), in Hz.
STATS_HZ = 50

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

def floatToCurrent(fval):
    if fval < 0.000001:
        return f"{fval * 1000000000:.1f} nA"
    elif fval < 0.001:
        return f"{fval * 1000000:.1f} μA"
    elif fval < 1:
        return f"{fval * 1000:.1f} mA"
    else:
        return f"{fval:.2f} A"

class ChartViewWithMouseover(QChartView):
    """QChartView subclass that draws a crosshair and tooltip on mouse hover."""

    # Width / height ratio for the graph.
    # 2.2 means the graph is 2.2 times wider than it is tall.
    ASPECT_RATIO = 1.8

    def __init__(self, chart, parent=None):
        super().__init__(chart, parent)
        self.setMouseTracking(True)

        # Let the layout expand the chart horizontally, but calculate its
        # preferred height from the current width so the aspect ratio stays
        # constant while the application window is resized.
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

        # Crosshair lines drawn via the scene overlay
        self._crosshair_x = None   # vertical line item
        self._crosshair_y = None   # horizontal line item
        self._tooltip_bg  = None   # tooltip background rect
        self._tooltip_txt = None   # tooltip text item

        # Pen for the crosshair
        self._crosshair_pen = QPen(QColor(200, 200, 200, 180))
        self._crosshair_pen.setWidth(1)
        self._crosshair_pen.setStyle(Qt.PenStyle.DashLine)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return max(1, int(width / self.ASPECT_RATIO))

    def sizeHint(self):
        hint = super().sizeHint()
        width = max(480, hint.width())
        hint.setWidth(width)
        hint.setHeight(self.heightForWidth(width))
        return hint

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _plot_rect(self) -> QRectF:
        """Return the chart plot area in *view* (widget pixel) coordinates."""
        # plotArea() is in scene coordinates of the chart's internal scene.
        # mapToPosition / mapToValue work in that same scene space, so we
        # need to convert to our view coordinates for drawing overlay items.
        scene_rect = self.chart().plotArea()
        # The chart is a QGraphicsItem inside the view's scene; map via scene.
        top_left     = self.mapFromScene(self.chart().mapToScene(scene_rect.topLeft()))
        bottom_right = self.mapFromScene(self.chart().mapToScene(scene_rect.bottomRight()))
        return QRectF(QPointF(top_left),QPointF(bottom_right))

    def _log_y_to_current(self, log_y: float) -> float:
        """Convert axis Y value (log10 scale, 0=1nA, 9=1A) to amperes."""
        # axis_y value = log10(current_A) + 9  →  current_A = 10^(y - 9)
        return 10 ** (log_y - 9)

    def _chart_value_at(self, pos) -> QPointF | None:
        """
        Map a view-local QPoint to chart data coordinates.
        Returns QPointF(x_seconds, y_log) or None if outside the plot area.
        """
        plot = self._plot_rect()
        if not plot.contains(QPointF(pos)):
            return None

        # mapToValue expects a point in the chart's *scene* coordinate space.
        scene_pos = self.mapToScene(pos)
        chart_scene_pos = self.chart().mapFromScene(scene_pos)
        return self.chart().mapToValue(chart_scene_pos)

    # ------------------------------------------------------------------
    # Qt event overrides
    # ------------------------------------------------------------------

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        value = self._chart_value_at(pos)

        if value is None:
            self._hide_crosshair()
        else:
            self._show_crosshair(pos, value)

        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hide_crosshair()
        super().leaveEvent(event)

    # ------------------------------------------------------------------
    # Crosshair drawing (painted directly on the widget via paintEvent)
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        super().paintEvent(event)

        if self._crosshair_x is None:
            return  # nothing to draw

        x_view, y_view, x_data, y_data = self._crosshair_x
        plot = self._plot_rect()

        painter = QPainter(self.viewport())
        painter.setPen(self._crosshair_pen)

        # Vertical line
        painter.drawLine(int(x_view), int(plot.top()), int(x_view), int(plot.bottom()))
        # Horizontal line
        painter.drawLine(int(plot.left()), int(y_view), int(plot.right()), int(y_view))

        # Tooltip
        current_A = self._log_y_to_current(y_data)
        x_seconds = x_data
        label = f"t={x_seconds:.1f}s  {floatToCurrent(current_A)}"

        font = QFont("Arial", 9)
        painter.setFont(font)
        fm = painter.fontMetrics()
        pad = 4
        tw = fm.horizontalAdvance(label) + pad * 2
        th = fm.height() + pad * 2

        # Position tooltip so it doesn't go off-screen
        tx = x_view + 12
        ty = y_view - th - 6
        if tx + tw > plot.right():
            tx = x_view - tw - 6
        if ty < plot.top():
            ty = y_view + 6

        # Background
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(40, 40, 40, 200))
        painter.drawRoundedRect(int(tx), int(ty), int(tw), int(th), 3, 3)

        # Text
        painter.setPen(QColor(240, 240, 240))
        painter.drawText(int(tx + pad), int(ty + pad + fm.ascent()), label)

        painter.end()

    # ------------------------------------------------------------------
    # Show / hide helpers
    # ------------------------------------------------------------------

    def _show_crosshair(self, pos, value: QPointF):
        """Store crosshair state and trigger a repaint."""
        x_data = value.x()
        y_data = value.y()
        y_view = pos.y()

        # Snap y to the series data point closest to the hovered x position
        series_list = self.chart().series()
        if series_list:
            pts = series_list[0].points()
            if pts:
                closest = min(pts, key=lambda p: abs(p.x() - x_data))
                y_data = closest.y()
                chart_pt = self.chart().mapToPosition(QPointF(x_data, y_data))
                scene_pt = self.chart().mapToScene(chart_pt)
                y_view = self.mapFromScene(scene_pt).y()

        # Store as (x_pixel, y_pixel, x_data, y_data)
        self._crosshair_x = (pos.x(), y_view, x_data, y_data)
        self.viewport().update()

    def _hide_crosshair(self):
        self._crosshair_x = None
        self.viewport().update()


class ImageManipulator(QWidget):
    def __init__(self):
        super().__init__()
        
        self.time_to_exit = False

        self.bg_color = "#333333"
        self.stats_hz = STATS_HZ
        self.graph_seconds = 30
        self.graph_num_samples = self.graph_seconds * self.stats_hz
        self.receiver = Receiver()
        self.receiver.setWidgetRef(self)
        self.sender_obj = Sender()
        self.xval = 0.2
        self.i_avg = 0
        self.i_avg_accumulator = 0
        self.yval_max = 0
        self.yval_min = 1000
        self.dial_width = 500
        self.dial_xoffset = 0
        self.dial_yoffset = 0
        
        self.setWindowTitle("Joulescope Current Visualizer")
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(self.bg_color))
        self.setPalette(pal)
        self.resize(1400, 750)

        # Scene and View setup
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setBackgroundBrush(QBrush(QColor(self.bg_color)))
        self.view.setFrameStyle(QFrame.Shape.NoFrame)

        # Connect the signal
        self.sender_obj.avgValueSignal.connect(self.receiver.setAvgValue)

        # Load and add image
        self.pm_background = QPixmap("background.png") # Path to your image
        self.pm_pointer1 = QPixmap("pointer.png")
        self.pm_pointer2 = QPixmap("pointer2.png")
        self.pic_background = QGraphicsPixmapItem(self.pm_background)
        self.pic_background.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.pic_pointer1 = QGraphicsPixmapItem(self.pm_pointer1)
        self.pic_pointer2 = QGraphicsPixmapItem(self.pm_pointer2)
        self.pic_background.setTransformOriginPoint(0,0) # Set origin to center
        self.scene.addItem(self.pic_background)
        self.scene.addItem(self.pic_pointer1)
        self.scene.addItem(self.pic_pointer2)

        # Create a QGraphicsSimpleTextItem for showing the instant current value
        self.text_amp_value = QGraphicsSimpleTextItem("---")
        label_font = QFont("Arial", 16)
        label_font.setBold(True)
        self.text_amp_value.setFont(label_font)
        self.scene.addItem(self.text_amp_value)

        self.text_voltage_value = QGraphicsSimpleTextItem("0 V")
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
        self.decimate_factor = 2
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

        # 4. Create a ChartViewWithMouseover to display the chart
        self.avg_chart_view = ChartViewWithMouseover(self.avg_chart)
        self.avg_chart_view.setStyleSheet("background-color: transparent;")
        
        # Optional: Enable anti-aliasing for smoother lines
        self.avg_chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        button_font = QFont("Arial", 18)

        


        self.script_paused = False
        self.button_pause_play = QPushButton("Pause")
        self.button_pause_play.clicked.connect(self.onButtonPausePlay)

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
        
        self.button_range_2.setFont(button_font)
        self.button_range_3.setFont(button_font)
        self.button_range_4.setFont(button_font)
        self.button_range_5.setFont(button_font)
        self.button_range_6.setFont(button_font)
        self.button_pause_play.setFont(button_font)

        # Side-by-side instrument area: dial on the left, graph on the right
        self.view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        # ChartViewWithMouseover already has a height-for-width size policy
        # that maintains the selected graph aspect ratio.

        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(12)
        # About 20% less graph width than the previous 5:7 split.
        top_layout.addWidget(self.view, 7)
        top_layout.addWidget(self.avg_chart_view, 6, Qt.AlignmentFlag.AlignVCenter)

        # Large average-current display beneath the dial and graph.
        # The original average font was 13 pt; 65 pt is exactly 5x larger.
        self.label_average = QLabel("Average: ---")
        average_font = QFont("Arial", 100)
        average_font.setBold(True)
        self.label_average.setFont(average_font)
        self.label_average.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_average.setStyleSheet("color: red;")
        self.label_average.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout()
        layout.addLayout(top_layout, 1)
        layout.addSpacing(100)
        layout.addWidget(self.label_average)
        layout.addSpacing(100)
        layout.addLayout(layout_range_buttons)
        layout.addWidget(self.button_pause_play)
        self.setLayout(layout)

    def setAmpValue(self, current, voltage):
        self.sender_obj.avgValueSignal.emit(current, voltage)

    def onButtonPausePlay(self):
        self.script_paused = not self.script_paused
        if self.script_paused:
            self.button_pause_play.setText("Play")
        else:
            self.button_pause_play.setText("Pause")
            self.onReset()

    def onReset(self):
        self.data.clear()
        self.data_decimated.clear()
        self.decimate_avg = 0
        self.decimate_counter = 0
        self.i_avg_accumulator = 0
        self.yval_max = 0
        self.yval_min = 1000
        self.axis_x.setRange(0, self.graph_seconds)

    def setTimeRange(self, seconds, decimate_factor=2):
        self.graph_seconds = seconds
        self.graph_num_samples = seconds * self.stats_hz
        self.decimate_factor = decimate_factor
        self.onReset()

    def onButtonRange5sec(self):
        self.setTimeRange(5)

    def onButtonRange30sec(self):
        self.setTimeRange(30)

    def onButtonRange1minute(self):
        self.setTimeRange(60)

    def onButtonRange2minute(self):
        self.setTimeRange(2 * 60)

    def onButtonRange5minute(self):
        self.setTimeRange(5 * 60)

    def closeEvent(self, event: QCloseEvent):
        self.time_to_exit = True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        
        
        new_size = event.size()

        # The layout manages the graph size.  Only the dial graphics need
        # explicit scaling inside the left-hand QGraphicsView.
        view_size = self.view.viewport().size()
        available_width = max(1, view_size.width())
        available_height = max(1, view_size.height())

        # Keep the 1024x1024 background square and leave a little margin.
        self.dial_width = min(available_width * 0.98, available_height * 0.98)
        self.dial_xoffset = max(0, (available_width - self.dial_width) / 2)
        dial_yoffset = max(0, (available_height - self.dial_width) / 2)

        self.pic_background.setScale(self.dial_width / 1024)
        self.pic_background.setPos(self.dial_xoffset, dial_yoffset)
        self.pic_background.setTransformationMode(Qt.TransformationMode.SmoothTransformation)

        self.pic_pointer1.setTransformOriginPoint(64, 448)
        self.pic_pointer1.setScale(self.dial_width / 640 * 0.65)
        self.pic_pointer1.setPos(
            self.dial_xoffset + self.dial_width / 2 - 64,
            dial_yoffset + self.dial_width / 2 - 448
        )
        self.pic_pointer1.setTransformationMode(Qt.TransformationMode.SmoothTransformation)

        self.pic_pointer2.setTransformOriginPoint(64, 448)
        self.pic_pointer2.setScale(self.dial_width / 640 * 0.65)
        self.pic_pointer2.setPos(
            self.dial_xoffset + self.dial_width / 2 - 64,
            dial_yoffset + self.dial_width / 2 - 448
        )
        self.pic_pointer2.setTransformationMode(Qt.TransformationMode.SmoothTransformation)

        # Store y offset for positioning current and voltage text.
        self.dial_yoffset = dial_yoffset

        # Keep the scene matched to the visible dial area.
        self.scene.setSceneRect(0, 0, available_width, available_height)
        
         # ---------------------------------------------------------
        # Scale average-current font with application size
        # ---------------------------------------------------------

        reference_size = min(new_size.width(), new_size.height())

        font_size = int(reference_size * 0.10)

        # Limit font size
        font_size = max(30, min(font_size, 140))

        average_font = QFont("Arial", font_size)
        average_font.setBold(True)

        self.label_average.setFont(average_font)

    def isTimeToExit(self):
        return self.time_to_exit
    
    def _onSetAmpValue(self, value, voltage):
        if self.script_paused:
            return
        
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

        if len(self.data_decimated) > (self.graph_num_samples // self.decimate_factor):
            self.data_decimated.pop(0)

        logvalue = math.log10(value) + 9

        # Set dials
        if value > 0:
            # Calculate average
            self.i_avg = self.i_avg_accumulator / len(self.data)

            rotval = - 135 + logvalue*(270/9)
            rotvalavg = - 135 + (math.log10(self.i_avg) + 9)*(270/9)
            self.pic_pointer1.setRotation(rotval)
            self.pic_pointer2.setRotation(rotvalavg)

        # Update text boxes
        self.text_amp_value.setText(floatToCurrent(value))
        #self.label_average.setText("Average: " + floatToCurrent(self.i_avg))
        self.label_average.setText("" + floatToCurrent(self.i_avg)) 
        self.text_voltage_value.setText(f"{voltage:.2f} V")
        #self.text_voltage_value.setX(320 - self.text_voltage_value.boundingRect().width()/2)

        dial_yoffset = getattr(self, "dial_yoffset", 0)
        self.text_amp_value.setPos(
            self.dial_xoffset + self.dial_width / 2 - self.text_amp_value.boundingRect().width()/2,
            dial_yoffset + (self.dial_width/2) + 40
        )
        self.text_voltage_value.setPos(
            self.dial_xoffset + self.dial_width / 2 - self.text_voltage_value.boundingRect().width()/2,
            dial_yoffset + (self.dial_width/2) + 75
        )
        
        if self.decimate_counter == 0:
            # Efficient update without clearing
            if logvaluedecimated > self.yval_max:
                self.yval_max = logvaluedecimated
            if logvaluedecimated < self.yval_min:
                self.yval_min = logvaluedecimated
            dt = self.decimate_factor / self.stats_hz  # seconds per decimated point
            new_points = [QPointF(i * dt, math.log10(val) + 9) for i, val in enumerate(self.data_decimated)]
            self.data_series.replace(new_points) 
            self.axis_y.setRange(self.yval_min - 0.5, self.yval_max + 0.5)
            self.update()
