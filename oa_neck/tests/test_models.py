from dynamixel_tools.models import (
    BAUD_TO_VALUE,
    VALUE_TO_BAUD,
    decode_hardware_errors,
)


def test_x_series_baud_mapping_round_trips():
    assert BAUD_TO_VALUE[1_000_000] == 3
    assert BAUD_TO_VALUE[4_000_000] == 6
    assert VALUE_TO_BAUD[3] == 1_000_000
    assert VALUE_TO_BAUD[6] == 4_000_000


def test_hardware_error_bits_are_decoded_in_bit_order():
    assert decode_hardware_errors(0x01 | 0x04 | 0x20) == (
        "input_voltage",
        "overheating",
        "overload",
    )


def test_unknown_hardware_error_bits_are_preserved():
    assert decode_hardware_errors(0x42) == ("unknown_0x02", "unknown_0x40")
