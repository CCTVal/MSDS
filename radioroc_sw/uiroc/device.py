
import uiroc.ndevice as ndevice

device = ndevice.Device()

# Global variables fake pass through

dev = None
connect_status = 1
status_message = "Click to connect."
fw_version = 0
brd_id = 0

# Nasty hack to make it seem as though the global variable were still here.
# The trick is that the variable don't change on their own. So update the
# globals after each call to the actual ftdi function, and it becomes
# impossible to see that they are not real.
def update_globals () -> None :
    global dev, connect_status, fw_version, status_message, brd_id
    dev            = device.device
    connect_status = device.connect_status
    status_message = device.status_message
    fw_version     = device.firmware_version
    brd_id         = device.board_id
    return

# Functions pass through

def read_word (add : int) -> str :
    res = device.read_word(add)
    update_globals()
    return res

def read_word_inner (address : int, slow : bool = False) -> int :
    res = device.read_word_inner(address, slow)
    update_globals()
    return res

def read_words_inner (address : int, length: int) -> bytes:
    res = device.read_words_inner(address, length)
    update_globals()
    return res

def read_words (add : int, length : int) -> bytes :
    res = device.read_words(add, length)
    update_globals()
    return res

def usb_get_status () -> int :
    res = device.usb_get_status()
    update_globals()
    return res

def read_ex (cnt : int) :
    res = device.read_ex(cnt)
    update_globals()
    return res

def write_word (add, word : str) -> None :
    res = device.write_word(add, word)
    update_globals()
    return res

def write_words (add, word : bytes, length : int) -> None :
    res = device.write_words(add, word, length)
    update_globals()
    return res

def write_bit (add : int, bit : int, val : int) :
    res = device.write_bit(add, bit, val)
    update_globals()
    return res

def get_status () :
    res = device.get_status()
    update_globals()
    return res

def get_description () :
    res = device.get_description()
    update_globals()
    return res

def get_serial_number () :
    res = device.get_serial_number()
    update_globals()
    return res

def get_device_list (serial_startswith : bytes) -> list[bytes] :
    res = ndevice.get_device_list(serial_startswith)
    update_globals()
    return res

def connect (serial_startswith : bytes, idx : int) -> None :
    res = device.connect(serial_startswith, idx)
    update_globals()
    return res

def reconnect (serial_startswith, idx) -> None :
    res = device.reconnect(serial_startswith, idx)
    update_globals()
    return res
