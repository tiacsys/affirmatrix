Tests
=====

.. test_case:: The heater is off at 91 °C
   :id: TC_OFF_ABOVE_LIMIT
   :suite: heater
   :test_function: test_off_above_limit
   :verifies: WH-REQ-1

.. test_case:: The heater is off when the sensor is broken
   :id: TC_OFF_WITHOUT_TEMPERATURE
   :suite: heater
   :test_function: test_off_without_temperature
   :verifies: WH-REQ-2

.. test_case:: The heater is on when the water is cold
   :id: TC_ON_WHEN_COLD
   :suite: heater
   :test_function: test_on_when_cold
   :verifies: WH-REQ-3
