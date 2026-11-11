import sys
import time
from PyQt6.QtWidgets import QApplication
from graphics import ImageManipulator, STATS_HZ
from pyjls import Writer, SignalType, DataType
from pyjoulescope_driver import Driver
import datetime
from threading import *

# todo should probably be part of pyjoulescope_driver
EPOCH = datetime.datetime(2018, 1, 1, tzinfo=datetime.timezone.utc).timestamp()  # seconds
SECOND = (1 << 30)

time_to_quit = False

def _time64_to_datetime(t64) -> datetime.datetime:
    ts = (t64 / SECOND) + EPOCH
    return datetime.datetime.fromtimestamp(ts)

def _time64_to_filename(t64, suffix=None) -> str:
    suffix = '.jls' if suffix is None else str(suffix)
    dt = _time64_to_datetime(t64)
    timestamp_str = dt.strftime('%Y%m%d_%H%M%S')
    return f'{timestamp_str}{suffix}'

class Monitor:
    ST_SCAN = 0
    ST_CAPTURE = 1

    def __init__(self, driver, device_prefix):
        self._driver = driver
        self._device_prefix = device_prefix
        # device_prefix is lowercase, e.g. 'u/js110/000415' or 'u/js220/002345'
        self._is_js110 = 'js110' in device_prefix.lower()
        # Native sample rate. On-instrument statistics (s/stats/scnt) are counted
        # in native-rate samples: JS110 = 2 MHz, JS220 = 1 MHz.
        self._fs = 2_000_000 if self._is_js110 else 1_000_000  # Hz
        self._summary_fs = STATS_HZ  # Hz
        self._stats_rate_reported = False
        self._summary_sample_id = 0
        self._summary_sample_id_offset = 0
        self._on_statistic_fn = self._on_statistic
        self._i_info = None
        self._v_info = None
        self._end_count = 0
        self._end_count_threshold = 2 * self._summary_fs  # 2 seconds
        self._state = self.ST_SCAN
        self._i_threshold = 0.001  # 1 mA
        self._detail_jls = None
        self._summary_jls = None
        self._summary_xlsx = None
        self._summary_xlsx_filename = None
        self._stat_buffer = []

        # Configure memory buffer for full-rate sample data
        self._rsp_topic = 'm/mem/001/!rsp'
        driver.publish('m/@/!add', 1)
        driver.publish('m/001/a/!add', 1)
        driver.publish('m/001/a/!add', 2)
        driver.publish('m/001/g/size', 500_000_000)
        driver.publish('m/001/s/001/topic', f'{device_prefix}/s/i/!data')
        driver.publish('m/001/s/002/topic', f'{device_prefix}/s/v/!data')
        driver.subscribe('m/001/s/001/info', ['pub'], self._on_buffer_i_info)
        driver.subscribe('m/001/s/002/info', ['pub'], self._on_buffer_v_info)
        driver.subscribe(self._rsp_topic, ['pub'], self._on_mem_rsp)

    def _open_jls(self, filename, fs):
        """Open a JLS v2 file for the connected Joulescope.

        :param filename: The file path for the JLS write.
        :param fs: The sampling frequency in Hertz.
        :return: The open JLS file ready for writing.
        """
        _, model, serial_number = self._device_prefix.split('/')
        model = model.upper()
        wr = Writer(filename)
        wr.source_def(
            source_id=1,
            name=f'{model}-{serial_number}',
            vendor='Jetperch',
            model=model,
            version='',
            serial_number=serial_number,
        )
        wr.signal_def(
            signal_id=1,
            source_id=1,
            signal_type=SignalType.FSR,
            data_type=DataType.F32,
            sample_rate=fs,
            name='current',
            units='A',
        )
        wr.signal_def(
            signal_id=2,
            source_id=1,
            signal_type=SignalType.FSR,
            data_type=DataType.F32,
            sample_rate=fs,
            name='voltage',
            units='V',
        )
        return wr

    def _on_buffer_i_info(self, topic, value):
        # memory buffer contents for current
        self._i_info = value

    def _on_buffer_v_info(self, topic, value):
        # memory buffer contents for voltage
        self._v_info = value

    def _on_statistic(self, topic, value):
        """Callback for 50 Hz statistics."""
        # print(value)
        utc = value['time']['utc']['value'][0]
        if not self._stats_rate_reported:
            # Sanity check: print the actual statistics update rate once
            try:
                t = value['time']
                s0, s1 = t['samples']['value']
                fs = t['sample_freq']['value']
                print(f'{self._device_prefix}: statistics at {fs / (s1 - s0):.1f} Hz '
                      f'(expected {self._summary_fs} Hz)')
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                pass
            self._stats_rate_reported = True
        i_avg = value['signals']['current']['avg']['value']
        v_avg = value['signals']['voltage']['avg']['value']
        window.setAmpValue(i_avg, v_avg)

    def _summary_xlsx_close(self):
        if self._summary_xlsx is not None:
            self._summary_xlsx.save(self._summary_xlsx_filename)
            self._summary_xlsx = None

    def _on_mem_rsp(self, topic, value):
        pass

    def device_publish(self, topic, value):
        self._driver.publish(f'{self._device_prefix}/{topic}', value)

    def open(self):
        self._driver.open(self._device_prefix)
        self.device_publish('h/fs', self._fs)
        self.device_publish('s/stats/scnt', self._fs // self._summary_fs)
        if self._is_js110:
            self.device_publish('s/i/range/select', 'auto')
            self.device_publish('s/v/range/select', '15 V')
        else:
            self.device_publish('s/i/range/mode', 'auto')
            self.device_publish('s/v/range/select', '15 V')
            self.device_publish('s/v/range/mode', 'manual')  # as of 2023-03-24, auto not working well
        self.device_publish('s/i/ctrl', 1)
        self.device_publish('s/v/ctrl', 1)
        self.device_publish('s/stats/ctrl', 1)
        self._driver.subscribe(f'{self._device_prefix}/s/stats/value', ['pub'], self._on_statistic_fn)

    def close(self):
        self.device_publish('s/i/ctrl', 0)
        self.device_publish('s/v/ctrl', 0)
        self.device_publish('s/stats/ctrl', 0)
        self._driver.unsubscribe(f'{self._device_prefix}/s/stats/value', self._on_statistic_fn)
        self._driver.close(self._device_prefix)
        if self._summary_jls is not None:
            self._summary_jls.close()
        self._summary_xlsx_close()

def mon_start():
    with Driver() as driver:
        device_paths = driver.device_paths()
        if len(device_paths) == 0:
            print('No Joulescope found')
            return 1
        elif len(device_paths) > 1:
            print('Multiple Joulescope found')
            return 1
        device_prefix = device_paths[0]
        monitor = Monitor(driver, device_prefix)
        monitor.open()
        cnt = 0
        try:
            while not window.isTimeToExit():
                time.sleep(0.020)
                cnt += 1
        except KeyboardInterrupt:
            pass
        print("Monitor close")
        monitor.close()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = ImageManipulator()
    window.show()
    t1 = Thread(target=mon_start)
    t1.start()
    app.exec()
    sys.exit()
    window.close()