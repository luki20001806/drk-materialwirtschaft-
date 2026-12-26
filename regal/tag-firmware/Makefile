# Braucht nur: sudo apt install gcc-arm-none-eabi
CC = arm-none-eabi-gcc
CFLAGS = -mcpu=cortex-m4 -mthumb -mfloat-abi=soft -Os -g -std=gnu11 -Wall -Wextra -ffunction-sections -fdata-sections -ffreestanding -DNRF52832_XXAA -DNRF52 -isystem mdk
kisten-tag.hex: kisten-tag.elf
	arm-none-eabi-objcopy -O ihex $< $@
kisten-tag.elf: firmware.c mdk/system_nrf52.c nrf52832.ld
	$(CC) $(CFLAGS) firmware.c mdk/system_nrf52.c -nostartfiles -Wl,--gc-sections -T nrf52832.ld --specs=nano.specs --specs=nosys.specs -o $@
	arm-none-eabi-size $@
clean:
	rm -f *.elf *.hex
