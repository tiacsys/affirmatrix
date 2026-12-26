#include "heater.h"
#include <stdio.h>
#include <string.h>

/** At 91 °C the heater is off, even if the user has set 95 °C. */
bool test_off_above_limit(void)
{
	return !heater_is_on(91, 95);
}

/** A broken sensor gives -1000. The heater is off. */
bool test_off_without_temperature(void)
{
	return !heater_is_on(-1000, 60);
}

/** At 20 °C the heater is on. */
bool test_on_when_cold(void)
{
	return heater_is_on(20, 60);
}

#define RUN(n) printf("%s %s\n", #n, test_##n() ? "passed" : "failed")
int main(void)
{
	RUN(off_above_limit);
	RUN(off_without_temperature);
	RUN(on_when_cold);
}
