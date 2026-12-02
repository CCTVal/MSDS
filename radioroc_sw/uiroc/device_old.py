import os
import ctypes
from ctypes import *
import ftd2xx as ftd
from time import perf_counter
from enum import Enum

usb = cdll.LoadLibrary(os.path.dirname(__file__) + "/usb.dll")
usbDevId = 0
connect_status = 1
status_message = "Click to connect."
fw_version = 0
dev = None


def read_word(add):
    buffer = bytes(0x01)
    arrayRd = (ctypes.c_byte * 1).from_buffer(bytearray(buffer))
    rdByte = usb.UsbRd(usbDevId, add, arrayRd, 1)
    result = ctypes.string_at(arrayRd, 1)
    return "{0:08b}".format(int.from_bytes(result, byteorder='little'))

def read_words(add, length):
    buffer = bytearray(length)
    arrayRd = (ctypes.c_byte * length).from_buffer(buffer)
    rdByte = usb.UsbRd(usbDevId, add, arrayRd, length)
    result = ctypes.string_at(arrayRd, length)
    return result

class TXRX_STATUS(Enum):
    RXSTATUS = False
    TXSTATUS = True

def usb_get_status():
    return usb.USB_GetStatus(usbDevId, 0)

def read_ex(cnt):
    buffer = bytearray(cnt)
    arrayRd = (ctypes.c_byte * cnt).from_buffer(buffer)
    num_frames = ctypes.c_int()
    frame_size_array = (ctypes.c_ubyte * 256)()
    rdByte = usb.UsbReadEx(usbDevId, arrayRd, cnt, ctypes.byref(num_frames), frame_size_array)
    result = ctypes.string_at(arrayRd, cnt)
    return result

def reset_device():
    None

def write_word(add, word: str):
    b_word = int(word, 2).to_bytes(1, byteorder='little')
    wrByte = usb.UsbWrt(usbDevId, add, b_word, 1)

def write_words(add, word: bytes, length: int):
    wrByte = usb.UsbWrt(usbDevId, add, word, length)

def write_bit(add: int, bit: int, val: int):
    wd = read_word(add)
    wd = wd[:7-bit] + val + wd[7-bit+1:]
    write_word(add, wd)
    return wd

def get_status():
    if read_word(100) != "00000000": return 0
    else: return 1

def get_description():
    return dev

def get_serial_number():
    return dev

def get_device_list(serial_startswith):
    ftd.createDeviceInfoList()
    device_list = ftd.listDevices()
    if device_list is not None and len(device_list) > 0:
        lst = [x for x in device_list if x.startswith(serial_startswith)]
        return [str(d)[2:-1] for d in lst if 'A' in str(d)]
    return []
    
def connect(serial_startswith, idx):
    global usbDevId, connect_status, fw_version, dev, status_message
    fw_version = 0
    try:
        if usbDevId > 0:
            usb.CloseUsbDevice(usbDevId)
            usbDevId = 0
            status_message = "Click to connect."
            connect_status = 1
            return

        device_list = None
        
        print(f"Plugged?: {usb.USB_FindDevices(b'PCB_RADIOROCv2 A')}") # ? needed for OpenUsbDevice to work ?

        nb_devices = ftd.createDeviceInfoList()
        if nb_devices > 0:
            device_list = ftd.listDevices()

            dev = device_list[idx]
            usbDevId = usb.OpenUsbDevice(dev)
            if usbDevId == 0:
                connect_status = 2
                status_message = f"Connection error."
                return

            print(f"device: {dev}, ID: {usbDevId}")

            verbose = ctypes.c_bool()
            verbose.value = False
            set_lt = usb.USB_SetLatencyTimer(usbDevId, 2)
            set_buf_size = usb.USB_SetXferSize(usbDevId, 8192, 32768)
            set_time_outs = usb.USB_SetTimeouts(usbDevId, 20, 20)
            usb_open = usb.USB_Init(usbDevId, ctypes.byref(verbose))
            checking_state = usb.UsbSetIntCheckingState(False)

            if set_lt & set_buf_size & set_time_outs & usb_open & checking_state:
                subadd100 = read_word(100)
                if subadd100 != "00000000":
                    fw_version = int(subadd100, 2)
                    write_word(0, "00111111")
                    write_word(1, "01000000")
                    
                    dok = True
                    start_time = perf_counter()
                    for i in range(100):
                        w2 = "{0:08b}".format(i)
                        write_word(2, w2)
                        if (read_word(2) != w2):
                            dok = False
                    stop_time = perf_counter()
                    write_word(2, "00000000")
                    total_time = stop_time - start_time
                    print(f"USB wr/rd: {total_time / 100 * 1000} ms - data ok: {dok}")

                    status_message = f"Device connected, click to disconnect.\n\nDevice: {dev.decode('utf-8')}\nFirmware version: {fw_version}"
                    connect_status = 0
                else:
                    usb.CloseUsbDevice(usbDevId)
                    status_message = "FPGA couldn't be reached. Please check the device power supply."
                    connect_status = 3
                    usbDevId = 0
        else:
            connect_status = 4
            status_message = "No device detected, plug/power on your device and click to connect."
    except Exception as err:
        print(err)
        dev = None
        connect_status = 5
        status_message = "Exception raised!"
        return
