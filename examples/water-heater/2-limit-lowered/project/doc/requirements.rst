Requirements
============

.. userneed:: The water does not boil over
   :id: WH-NEED-1

   The water in the tank never boils over.

.. userneed:: The water is warm
   :id: WH-NEED-2

   The water reaches the temperature that the user has set, up to the limit.

.. requirement:: The heater is off above the limit
   :id: WH-REQ-1
   :refines: WH-NEED-1

   While the water is hotter than 85 °C, the heater shall be off.

.. requirement:: The heater is off without a valid temperature
   :id: WH-REQ-2
   :refines: WH-NEED-1

   If the sensor gives no valid temperature, then the heater shall be off.

.. requirement:: The heater warms cold water
   :id: WH-REQ-3
   :refines: WH-NEED-2

   While the sensor gives a valid temperature, and the water is colder than the
   set temperature and not hotter than the limit, the heater shall be on.
