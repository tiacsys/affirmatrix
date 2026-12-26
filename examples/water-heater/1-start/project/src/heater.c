#include "heater.h"

bool temperature_is_valid(int celsius)
{
	return celsius >= 0 && celsius <= 120;
}

bool heater_is_on(int celsius, int set_celsius)
{
	const int limit = 90;

	if (!temperature_is_valid(celsius) || celsius > limit) {
		return false;
	}
	return celsius < set_celsius;
}
