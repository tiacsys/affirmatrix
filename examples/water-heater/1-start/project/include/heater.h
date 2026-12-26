#include <stdbool.h>

/**
 * @defgroup heater Heater
 * @{
 */

/** Whether a sensor value is a temperature that water in the tank can have. */
bool temperature_is_valid(int celsius);

/** Whether the heater is on, for the measured and the set temperature. */
bool heater_is_on(int celsius, int set_celsius);

/** @} */
