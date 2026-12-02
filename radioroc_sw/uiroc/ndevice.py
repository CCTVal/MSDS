import time
import ftd2xx

################################################################################
# Constants                                                                    #
################################################################################

USB_HEADER : int = 0xAA
USB_FOOTER : int = 0x55

# See read_word for more information about this. The delay is in seconds.
KILLER_READ_AVOIDANCE_DELAY : float = 0.01

################################################################################
# Exceptions                                                                   #
################################################################################

class DeviceException (Exception) :
    pass

class DeviceHeaderException (DeviceException) :
    pass

class DeviceFooterException (DeviceException) :
    pass

class DeviceNotConnectedException (DeviceException) :
    pass

class DeviceStatusException (DeviceException) :
    pass

class DeviceLengthException (DeviceException) :
    pass

################################################################################
# Helper functions                                                             #
################################################################################

def encode_read_request (address : int, length : int) -> bytes :
    assert isinstance(address, int) and (0 <= address <=    127)
    assert isinstance(length,  int) and (1 <= length  <= 65_536)
    blength = (length - 1).to_bytes(2, byteorder="little")
    frame = bytearray()
    frame.append(USB_HEADER)
    frame.append(blength[0])
    frame.append(address + 128)
    frame.append(blength[1])
    frame.append(USB_FOOTER)
    return bytes(frame)

def encode_write_request (address : int, words : bytes) -> bytes :
    assert isinstance(address, int) and (0 <= address <= 127)
    assert isinstance(words,   bytes)
    length : int = len(words)
    assert 1 <= length <= 256
    frame = bytearray()
    frame.append(USB_HEADER)
    frame.append(length - 1)
    frame.append(address)
    frame.extend(words)
    frame.append(USB_FOOTER)
    return bytes(frame)

def assert_length (expected_length : int, actual_length : int, status : int) -> None :
    assert isinstance(expected_length, int) and 0 <= expected_length <= 65_535
    assert isinstance(actual_length,   int) and 0 <= actual_length   <= 65_535
    if actual_length != expected_length :
        raise DeviceLengthException("USB data length error : expected {0}, got {1}, with status {2}.".format(expected_length, actual_length, status))
    return

def assert_is_header (data : int, status : int) -> None :
    assert isinstance(data, int) and 0 <= data <= 255
    if data != USB_HEADER :
        raise DeviceHeaderException("With status {0}.".format(status))
    return

def assert_is_footer (data : int, status : int) -> None :
    assert isinstance(data, int) and 0 <= data <= 255
    if data != USB_FOOTER :
        raise DeviceHeaderException("With status {0}.".format(status))
    return

################################################################################
# Functions that do no require connection                                      #
################################################################################

def get_device_list (serial_startswith : bytes) -> list[bytes] :
    assert isinstance(serial_startswith, bytes)
    # Get the list of serial numbers of all devices
    ftd2xx.createDeviceInfoList()
    device_list = ftd2xx.listDevices()
    if device_list is None :
        return []
    if len(device_list) <= 0 :
        return []
    # Keep only the serial numbers of devices with the correct prefix
    device_list_type = []
    for device in device_list :
        if device.startswith(serial_startswith) :
            device_list_type.append(device)
            pass
        pass
    # Keep only the serial numbers of devices with the correct suffix
    device_list_side = []
    for device in device_list_type :
        if 'A' in str(device)[2:-1] :
            device_list_side.append(device)
            pass
        pass
    return device_list_side

class Device :

    def __init__ (self) -> None :
        self.device = None
        self.connect_status = 1
        self.status_message = "Click to connect."
        self.firmware_version = 0
        self.board_id = 0
        return
    
    def read_word_inner (self, address : int, slow : bool = False) -> int :
        assert isinstance(address, int) and (0 <= address <= 127)
        if self.device is None:
            raise DeviceNotConnectedException()
        status = self.device.getEventStatus()
        if status != 0:
            raise DeviceStatusException("device.read_word ft status error : {0}".format(status))
        if slow :
            # This delay is meant to avoid the killer read access pattern (many small communications, all reads, in a tight loop).
            # Typically, you do not need the slow read, unless you are doing something like this :
            # >> let i : int = 0;
            # >> while i < VERY_LARGE_NUMBER {
            # >>   i += read_word(REGISTER_ADDRESS_1);
            # >>   i += read_word(REGISTER_ADDRESS_2);
            # >> }
            # That sort of loop is an almost guaranteed crash.
            time.sleep(KILLER_READ_AVOIDANCE_DELAY)
        frame = encode_read_request(address, 1)
        self.device.write(frame)
        expected_length_of_response : int = 5
        res = self.device.read(expected_length_of_response)
        status = self.device.getEventStatus()
        assert_length(expected_length_of_response, len(res), status)
        assert_is_header(res[ 0], status)
        assert_is_footer(res[-1], status)
        return res[3]
    
    def read_word (self, add : int) -> str :
        try :
            res = self.read_word_inner(add)
            return "{0:08b}".format(res)
        except Exception as e :
            print("device.read_word(" + str(add) + ") => " + type(e).__name__ + " : " + str(e))
            return "00000000"
        return "00000000"

    def read_words_inner (self, address : int, length: int) -> bytes :
        assert isinstance(address, int) and (0 <= address <=    127)
        assert isinstance(length,  int) and (1 <= length  <= 65_535)
        if self.device is None:
            raise DeviceNotConnectedException()
        status = self.device.getEventStatus()
        if status != 0:
            raise DeviceStatusException("device.read_word ft status error : {0}".format(status))
        frame = encode_read_request(address, length)
        self.device.write(frame)
        expected_length_of_response : int = length + 4
        res = self.device.read(expected_length_of_response)
        assert_length(expected_length_of_response, len(res), status)
        assert_is_header(res[ 0], status)
        assert_is_footer(res[-1], status)
        return res[3:-1]

    def read_words (self, add : int, length : int) -> bytes :
        try :
            return self.read_words_inner(add, length)
        except Exception as e :
            print("device.read_words(" + str(add) + ", " + str(length) + ") => " + type(e).__name__ + " : " + str(e))
            return b''
        return b''

    def usb_get_status (self) -> int :
        if self.device is None:
            print("device.usb_get_status: no device connected")
            return 0
        if self.device.getEventStatus() != 0:
            print(f"device.usb_get_status ft status error: {self.device.getEventStatus()}")
            return 0
        return self.device.getQueueStatus()

    def read_ex (self, cnt : int) :
        ret = bytearray()
        if self.device is None:
            print("device.read_ex: no device connected")
            return ret
        if self.device.getEventStatus() != 0:
            print(f"device.read_ex ft status error: {self.device.getEventStatus()}")
            return ret
        res = self.device.read(cnt)
        if len(res) == 0 or res[0] != 170 or res[-1] != 85:
            print("device.read_ex: USB data error, reseting device")
            if self.device.getEventStatus() != 0 :
                print(f"device.read_ex ft status : {self.device.getEventStatus()}")
            self.device.resetDevice()
            return ret
        return res[3:259]+res[263:-1]

    def write_word_inner (self, address : int, data : int) -> None :
        assert isinstance(address, int) and (0 <= address <= 127)
        assert isinstance(data,    int) and (0 <= data    <= 255)
        self.write_word(address, "{:08b}".format(data))
        return

    def write_word (self, add, word : str) -> None :
        if self.device is None:
            print("no device connected")
            return
        if self.device.getEventStatus() != 0:
            print(f"device.write_word ft status error: {self.device.getEventStatus()}")
            return
        encapsulated_data = b'\xaa\x00' + add.to_bytes(1, byteorder="little") + int(word, 2).to_bytes(1, byteorder="little") + b'\x55'
        self.device.write(encapsulated_data)
        return

    def write_words (self, add, word : bytes, length : int) -> None :
        if self.device is None:
            print("no device connected")
            return
        if self.device.getEventStatus() != 0:
            print(f"device.write_words ft status error: {self.device.getEventStatus()}")
            return
        encapsulated_data = b'\xaa' + (length - 1).to_bytes(1, byteorder="little") + add.to_bytes(1, byteorder="little") + word + b'\x55'
        self.device.write(encapsulated_data)
        return

    def write_bit (self, add : int, bit : int, val : int) :
        wd = self.read_word(add)
        wd = wd[:7-bit] + val + wd[7-bit+1:]
        self.write_word(add, wd)
        return wd

    def get_status (self) :
        if self.device is not None:
            try:
                return self.device.getEventStatus()
            except:
                return
        return

    def get_description (self) :
        if self.device is not None:
            return self.device.getDeviceInfo()["description"]
        return

    def get_serial_number (self) :
        if self.device is not None:
            return self.device.getDeviceInfo()["serial"]
        return

    def connect (self, serial_startswith : bytes, idx : int) -> None :
        self.firmware_version = 0
        try:
            if self.get_status() == 0:
                print("disconnected")
                self.device.close()
                self.device = None
                self.connect_status = 1
                self.status_message = "Click to connect."
                self.firmware_version = 0
                return

            device_list = get_device_list(serial_startswith)
            print(device_list)

            if (device_list is None) or (len(device_list) <= 0) :
                print("no device found")
                self.connect_status = 4
                self.status_message = "No device detected, plug/power on your device and click to connect."
                print(self.status_message)
                return

            lst = device_list
            self.board_id = str(lst[idx])[2:-2]
            self.device = ftd2xx.openEx(lst[idx])
            print(self.device.getDeviceInfo())
            #
            if self.get_status() != 0:
                self.device.close()
                self.device = None
                self.connect_status = 2
                self.status_message = f"Connection error, FTDI chip status: {self.get_status()}."
                print(self.status_message)
                return
            #
            self.device.setUSBParameters(8192, 32768)
            self.device.setTimeouts(50, 50)
            self.device.setLatencyTimer(0)
            #
            time.sleep(0.1)
            subadd100 = self.read_word(100)
            #
            if (subadd100 == "00000000") or (self.get_status() != 0) :
                self.device.close()
                self.device = None
                self.connect_status = 3
                self.status_message = "FPGA couldn't be reached. Please check the device power supply."
                print(self.status_message)
                return
            #
            print(f"fw version: {int(subadd100,2)}")
            self.write_word(0, "00111111")
            self.write_word(1, "01000000")
            self.connect_status = 0
            self.firmware_version = int(subadd100, 2)
            #
            dok = True
            start_time = time.perf_counter()
            for i in range(10):
                w2 = "{0:08b}".format(i)
                self.write_word(2, w2)
                if (self.read_word(2) != w2):
                    dok = False
            stop_time = time.perf_counter()
            self.write_word(2, "00000000")
            total_time = stop_time - start_time
            print(f"USB wr/rd: {total_time / 10 * 1000} ms - data ok: {dok}")
            #
            self.status_message = f"Device connected, click to disconnect.\n\nDescription: {self.get_description().decode('utf-8')}\nSerial number: {self.get_serial_number().decode('utf-8')}\nFirmware version: {self.firmware_version}"
            print(self.status_message)
            return
        except Exception as err:
            print(err)
            self.device = None
            self.connect_status = 5
            self.status_message = "Exception raised!"
            print(self.status_message)
            return

    def reconnect (self, serial_startswith, idx) -> None :
        self.device.resetDevice()
        self.connect(serial_startswith, idx)
        return
    
