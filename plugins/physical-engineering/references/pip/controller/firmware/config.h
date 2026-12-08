// SPDX-License-Identifier: GPL-3.0-or-later
// Pip revision A. Local Betaflight 4.5.3 target, component side up, FRONT at the nose.
#pragma once

#define FC_TARGET_MCU STM32F405
#define BOARD_NAME PIPF405
#define MANUFACTURER_ID LOCL
#define SYSTEM_HSE_MHZ 8

#define USE_GYRO
#define USE_ACC
#define USE_GYRO_SPI_ICM42688P
#define USE_ACC_SPI_ICM42688P
#define GYRO_1_SPI_INSTANCE SPI1
#define SPI1_SCK_PIN PA5
#define SPI1_SDI_PIN PA6
#define SPI1_SDO_PIN PA7
#define GYRO_1_CS_PIN PA4
#define GYRO_1_EXTI_PIN PB0
// U2 pin 1 upper left. Map sensor (+right, +forward, +up) to (+forward, +left, +up).
#define GYRO_1_ALIGN CW90_DEG
#define SPI1_RX_DMA_OPT 0
#define SPI1_TX_DMA_OPT 0
#define DEFAULT_PID_PROCESS_DENOM 2

#define UART1_TX_PIN PA9
#define UART1_RX_PIN PA10
#define SERIALRX_UART SERIAL_PORT_USART1
#define SERIALRX_PROVIDER SERIALRX_CRSF
#define DEFAULT_FEATURES FEATURE_TELEMETRY
#define UART2_TX_PIN PA2
#define UART2_RX_PIN PA3
#define MSP_UART SERIAL_PORT_USART2

#define ADC_INSTANCE ADC1
// Use DMA2 stream 4. SPI1 already uses streams 0 and 3.
#define ADC1_DMA_OPT 1
#define ADC_VBAT_PIN PA0
#define DEFAULT_VOLTAGE_METER_SOURCE VOLTAGE_METER_ADC
#define DEFAULT_VOLTAGE_METER_SCALE 20
#define DEFAULT_CURRENT_METER_SOURCE CURRENT_METER_NONE

// Quad X. PB9 lacks a separate channel DMA request on the F405.
// TIM4 update DMA feeds all four compare registers in one burst.
#define MOTOR1_PIN PB6
#define MOTOR2_PIN PB7
#define MOTOR3_PIN PB8
#define MOTOR4_PIN PB9
#define TIMER_PIN_MAPPING \
    TIMER_PIN_MAP(0, PB6, 1,  0) \
    TIMER_PIN_MAP(1, PB7, 1,  0) \
    TIMER_PIN_MAP(2, PB8, 1,  0) \
    TIMER_PIN_MAP(3, PB9, 1, -1)
#define DEFAULT_MOTOR_DSHOT_SPEED PWM_TYPE_DSHOT300
#define DEFAULT_DSHOT_BURST DSHOT_DMAR_ON
#define DEFAULT_DSHOT_BITBANG DSHOT_BITBANG_OFF
#define DEFAULT_DSHOT_TELEMETRY DSHOT_TELEMETRY_OFF
