# foxBMS 2 Official Specification Modules (v1.5.0)


======================================================================
## BMS Application (State Machine & Failsafe)
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/v1.5.0/docs/software/modules/application/bms/bms.rst
======================================================================

.. include:: ../../../../macros.txt
.. include:: ../../../../units.txt

.. _BMS_MODULE:

BMS Module
==========

Module Files
------------

Driver
^^^^^^

- ``src/app/application/bms/bms.c`` (`API <../../../../_static/doxygen/src/html/bms_8c.html>`__, `source <../../../../_static/doxygen/src/html/bms_8c_source.html>`__)
- ``src/app/application/bms/bms.h`` (`API <../../../../_static/doxygen/src/html/bms_8h.html>`__, `source <../../../../_static/doxygen/src/html/bms_8h_source.html>`__)

Configuration
^^^^^^^^^^^^^

- ``src/app/application/config/bms_cfg.h`` (`API <../../../../_static/doxygen/src/html/bms__cfg_8h.html>`__, `source <../../../../_static/doxygen/src/html/bms__cfg_8h_source.html>`__)

Unit Test
^^^^^^^^^

- ``tests/unit/app/application/bms/test_bms.c`` (`API <../../../../_static/doxygen/tests/html/test__bms_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__bms_8c_source.html>`__)

Detailed Description
--------------------
 |tbc|


======================================================================
## CAN Communication Driver
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/v1.5.0/docs/software/modules/driver/can/can.rst
======================================================================

.. include:: ./../../../../macros.txt
.. include:: ./../../../../units.txt

.. _CAN:

CAN
===

Module Files
------------

Driver
^^^^^^

- ``src/app/driver/can/can.c`` (`API <../../../../_static/doxygen/src/html/can_8c.html>`__, `source <../../../../_static/doxygen/src/html/can_8c_source.html>`__)
- ``src/app/driver/can/can.h`` (`API <../../../../_static/doxygen/src/html/can_8h.html>`__, `source <../../../../_static/doxygen/src/html/can_8h_source.html>`__)
- ``src/app/driver/can/cbs/can_helper.c`` (`API <../../../../_static/doxygen/src/html/can__helper_8c.html>`__, `source <../../../../_static/doxygen/src/html/can__helper_8c_source.html>`__)
- ``src/app/driver/can/cbs/can_helper.h`` (`API <../../../../_static/doxygen/src/html/can__helper_8h.html>`__, `source <../../../../_static/doxygen/src/html/can__helper_8h_source.html>`__)
- ``src/app/driver/can/cbs/can_cbs.h`` (`API <../../../../_static/doxygen/src/html/can__cbs_8h.html>`__, `source <../../../../_static/doxygen/src/html/can__cbs_8h_source.html>`__)

Configuration
^^^^^^^^^^^^^

- ``src/app/driver/config/can_cfg.c`` (`API <../../../../_static/doxygen/src/html/can__cfg_8c.html>`__, `source <../../../../_static/doxygen/src/html/can__cfg_8c_source.html>`__)
- ``src/app/driver/config/can_cfg.h`` (`API <../../../../_static/doxygen/src/html/can__cfg_8h.html>`__, `source <../../../../_static/doxygen/src/html/can__cfg_8h_source.html>`__)

Unit Test
^^^^^^^^^

- ``tests/unit/app/driver/can/test_can.c`` (`API <../../../../_static/doxygen/tests/html/test__can_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__can_8c_source.html>`__)
- ``tests/unit/app/driver/config/test_can_cfg.c`` (`API <../../../../_static/doxygen/tests/html/test__can__cfg_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__can__cfg_8c_source.html>`__)

Description
-----------

In ``can_cfg.c``, CAN messages are defined in two tables:

- ``can_txMessages[]`` for messages to be sent.
- ``can_rxMessages[]`` for messages to be received.

Messages to send
^^^^^^^^^^^^^^^^

The sent message parameters are:

- CAN ID of message to be sent.
- data length code, number of bytes to send. Default 8, maximum 8.
- repetition time, period of transmission in ms.
  Must be a multiple of 10.
- repetition phase, delay for the first transmission.
  Avoids sending all messages with same period at the same time.
- byte order, endianness (big or little endian) of CAN data.
- callback function, pointer to the function that is called when the message
  has to be sent.
- multiplexer, pointer to a number.
  This is used to multiplex data in CAN messages.
  A static variable must be defined to be used as multiplexer.

The data of the CAN message is divided into signals.
Data for each signal is prepared within the callback function.
The developer must implement the signals as needed by the application.

Two helper functions are defined for this task,
``CAN_TxSetMessageDataWithSignalData()`` and
``CAN_TxSetCanDataWithMessageData()``.
In the callback function, a ``uint64_t variable`` must be defined, which
represents the CAN message.
With the function ``CAN_TxSetMessageDataWithSignalData()``, the signal data
can be stored in the message data. The parameters are

- pointer to 64-bit CAN message.
- bit position in CAN message where the signal data must be stored.
- length of the signal data in the CAN message.
- signal data. Fox example, if data is a float, it must be cast
  to an integer before being passed to the function.
- endianness (big or little endian) of CAN data.

Once the CAN message is ready, the function
``CAN_TxSetCanDataWithMessageData()`` must be called.
It will store the CAN message in the variable used by the low-level driver for
the actual transmission.

The function ``CAN_PeriodicTransmit()`` is called every 10ms by the 10ms task.
It parses all the elements of ``can_txMessages[]``.
If the time has been reached to send the messages, the corresponding callback
function is called.

The message is then sent with the function ``CAN_DataSend()``.
The function ``CAN_DataSend()`` can also be used to send a CAN message directly
anywhere else in the code.

Messages to receive
^^^^^^^^^^^^^^^^^^^

The received message parameters are:

- CAN ID of message to be received.
- data length code, number of bytes to receive. Default 8, maximum 8.
- byte order, endianness (big or little endian) of CAN data.
- callback function: pointer to the function that is called when the message
  is received. The data of the CAN message is available within this
  function.


A receive queue called ``ftsk_canRxQueue`` is used as shown in
:ref:`queue-can-receive-code-queue` and
:ref:`queue-can-receive-code-vars`.

.. literalinclude:: ./../../../../../src/app/task/ftask/freertos/ftask_freertos.c
   :language: C
   :linenos:
   :start-after: /* INCLUDE MARKER FOR THE DOCUMENTATION; DO NOT MOVE can-documentation-rx-queue-handle-start-include */
   :end-before: /* INCLUDE MARKER FOR THE DOCUMENTATION; DO NOT MOVE can-documentation-rx-queue-handle-stop-include */
   :caption: Queue handle for CAN receive
   :name: queue-can-receive-code-queue

.. literalinclude:: ./../../../../../src/app/task/ftask/freertos/ftask_freertos.c
   :language: C
   :linenos:
   :start-after: /* INCLUDE MARKER FOR THE DOCUMENTATION; DO NOT MOVE can-documentation-rx-queue-vars-start-include */
   :end-before: /* INCLUDE MARKER FOR THE DOCUMENTATION; DO NOT MOVE can-documentation-rx-queue-vars-stop-include */
   :caption: Supporting variables for the queue of the CAN receive module
   :name: queue-can-receive-code-vars

When CAN messages are received, the CAN interrupt callback calls
``CAN_RxInterrupt()``. The message received is sent to the queue.
The function ``CAN_ReadRxBuffer()`` is called every 1ms by the 1ms task.
For each element in the queue, it checks if the CAN message ID matches
an ID of the RX message list ``can_rxMessages[]``. If this is the case,
the corresponding callback function is called.

In the callback function, a ``uint64_t variable`` must be defined, which
represents the CAN message. The helper function
``CAN_RxGetMessageDataFromCanData()`` **MUST** be called at the beginning.
It copies the CAN data retrieved by the low level driver into the message
variable. If necessary, the other helper function
``CAN_RxGetSignalDataFromMessageData()`` can be used to retrieve signal data
easily from the message. The parameters are

- 64-bit CAN message.
- bit position in CAN message where the signal data
  must be stored.
- length of the signal data in the CAN message.
- pointer to signal data.
- endianness (big or little endian) of CAN data.

The signal data is then available in the variable pointed to by the signal
data pointer.

A receive queue was used because usually the developer needs to access the
database in the callback of the receive function, but this must not be done in
an interrupt routine.
With the current implementation, the receive interrupt routine sends the
received data to the queue.
The ``CAN_ReadRxBuffer()`` function retrieves the messages from the queue and
calls the callbacks outside of the interrupt routine.

Configuration in |halcogen|
^^^^^^^^^^^^^^^^^^^^^^^^^^^

64 messages boxes are available for each CAN interface. 32 of them are
configured as transmit message boxes, the other half as receive message boxes
(with |halcogen|), so the macro ``CAN_NR_OF_TX_MESSAGE_BOX`` is set to 32.
It must be adapted if the number of transmit message boxes is changed.

Unfortunately, using |halcogen|, only the complete CAN interface and not the
individual message boxes can be configured if standard or extended identifiers
shall be used.

For this reason, four receive mailboxes (mailboxes 61-64) are hard-coded during
the initialization and overwrite the respective |halcogen| configuration for
these mailboxes.
The mailboxes are configured to receive all CAN messages
with an extended 29-bit identifier. This configuration is done in function
``CAN_ConfigureRxMailboxesForExtendedIdentifiers()``

Configuration errors in |halcogen|
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

When using the CAN interface ``CAN4``, special care has to be taken because of
a bug in |halcogen|. For more information, refer to
:ref:`HALCOGEN_TOOL_DOCUMENTATION`.

Additionally, there is a bug in |halcogen| regarding the CAN1 mailbox 42 as
described in :ref:`HALCOGEN_TOOL_DOCUMENTATION`.
The missing configuration for this mailbox is also done in function
``CAN_ConfigureRxMailboxesForExtendedIdentifiers()``.
Mailbox 42 is configured
to receive all CAN messages with a standard 11-bit identifier.


Callback definition
^^^^^^^^^^^^^^^^^^^

If a new file is needed for a new callback, it must be added in the
directory ``./src/app/driver/can/cbs``. The corresponding header is the file
``can_cbs.h`` in the same directory. The new callback file must also be added
to the ``wscript`` file in ``./src/app/driver``. For instance, if the file
``can_my_callback.c`` is added, the line

.. code-block:: python

    os.path.join("can", "cbs", "can_my_callback.c"),

must be added.


======================================================================
## Diagnosis Engine
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/v1.5.0/docs/software/modules/engine/diag/diag.rst
======================================================================

.. include:: ../../../../macros.txt
.. include:: ../../../../units.txt

.. _DIAGNOSIS_MODULE:

Diagnosis Module
================

Module Files
------------

Driver
^^^^^^

- ``src/app/engine/diag/diag.c`` (`API <../../../../_static/doxygen/src/html/diag_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag_8c_source.html>`__)
- ``src/app/engine/diag/diag.h`` (`API <../../../../_static/doxygen/src/html/diag_8h.html>`__, `source <../../../../_static/doxygen/src/html/diag_8h_source.html>`__)

Configuration
^^^^^^^^^^^^^

- ``src/app/engine/config/diag_cfg.c`` (`API <../../../../_static/doxygen/src/html/diag__cfg_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cfg_8c_source.html>`__)
- ``src/app/engine/config/diag_cfg.h`` (`API <../../../../_static/doxygen/src/html/diag__cfg_8h.html>`__, `source <../../../../_static/doxygen/src/html/diag__cfg_8h_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_can.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__can_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__can_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_contactor.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__contactor_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__contactor_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_current.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__current_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__current_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_current-sensor.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__current-sensor_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__current-sensor_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_deep-discharge.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__deep-discharge_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__deep-discharge_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_dummy.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__dummy_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__dummy_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_interlock.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__interlock_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__interlock_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_afe.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__afe_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__afe_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_plausibility.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__plausibility_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__plausibility_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_power-measurement.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__power-measurement_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__power-measurement_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_sbc.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__sbc_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__sbc_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_sys-mon.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__sys-mon_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__sys-mon_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_temperature.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__temperature_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__temperature_8c_source.html>`__)
- ``src/app/engine/diag/cbs/diag_cbs_voltage.c`` (`API <../../../../_static/doxygen/src/html/diag__cbs__voltage_8c.html>`__, `source <../../../../_static/doxygen/src/html/diag__cbs__voltage_8c_source.html>`__)

Unit Test
^^^^^^^^^

- ``tests/unit/app/engine/config/test_diag_cfg.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cfg_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cfg_8c_source.html>`__)
- ``tests/unit/app/engine/diag/test_diag.c`` (`API <../../../../_static/doxygen/tests/html/test__diag_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_can.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__can_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__can_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_contactor.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__contactor_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__contactor_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_current.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__current_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__current_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_current-sensor.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__current-sensor_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__current-sensor_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_deep-discharge.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__deep-discharge_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__deep-discharge_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_dummy.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__dummy_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__dummy_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_interlock.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__interlock_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__interlock_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_afe.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__afe_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__afe_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_plausibility.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__plausibility_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__plausibility_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_power-measurement.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__power-measurement_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__power-measurement_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_sbc.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__sbc_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__sbc_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_sys-mon.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__sys-mon_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__sys-mon_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_temperature.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__temperature_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__temperature_8c_source.html>`__)
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_voltage.c`` (`API <../../../../_static/doxygen/tests/html/test__diag__cbs__voltage_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__diag__cbs__voltage_8c_source.html>`__)

Detailed Description
--------------------

A detailed description on how to use the diagnosis module can be found in
:ref:`HOW_TO_USE_THE_DIAGNOSIS_MODULE`.

The diagnosis module is implemented as a central table
``diag_diagnosisIdConfiguration`` that maps the entries of ``DIAG_ID_e`` to
callbacks.
Whenever the diagnosis handler is called in the application code the
diagnosis module selects based on this table the appropriate callback.
It is in the responsibility of the callback to handle the reported issue.

In most implementations the callback sets according to the reported issue an
entry in the database for convenient use of error conditions.
An example is the CAN module that reports set error conditions from the
relevant tables in the database.
These entries are set from the callbacks of the diagnosis module.

In addition to the callbacks, several parameters of the occurring issue can be
set.
As an example the table configures whether an diagnosis entry has a fatal
severity.
The diagnosis module makes convenience functions available that allow for
scanning for fatal errors in order to react on any of these issues.


======================================================================
## Contactor Driver
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/v1.5.0/docs/software/modules/driver/contactor/contactor.rst
======================================================================

.. include:: ./../../../../macros.txt
.. include:: ./../../../../units.txt

.. _CONTACTOR:

Contactor
=========

Module Files
------------

Driver
^^^^^^

- ``src/app/driver/contactor/contactor.c`` (`API <../../../../_static/doxygen/src/html/contactor_8c.html>`__, `source <../../../../_static/doxygen/src/html/contactor_8c_source.html>`__)
- ``src/app/driver/contactor/contactor.h`` (`API <../../../../_static/doxygen/src/html/contactor_8h.html>`__, `source <../../../../_static/doxygen/src/html/contactor_8h_source.html>`__)

Configuration
^^^^^^^^^^^^^

- ``src/app/driver/config/contactor_cfg.c`` (`API <../../../../_static/doxygen/src/html/contactor__cfg_8c.html>`__, `source <../../../../_static/doxygen/src/html/contactor__cfg_8c_source.html>`__)
- ``src/app/driver/config/contactor_cfg.h`` (`API <../../../../_static/doxygen/src/html/contactor__cfg_8h.html>`__, `source <../../../../_static/doxygen/src/html/contactor__cfg_8h_source.html>`__)

Unit Test
^^^^^^^^^

- ``tests/unit/app/driver/contactor/contactor.c`` (`API <../../../../_static/doxygen/tests/html/tests__contactor_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__contactor_8c_source.html>`__)
- ``tests/unit/app/driver/config/contactor_cfg.c`` (`API <../../../../_static/doxygen/tests/html/tests__contactor__cfg_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__contactor__cfg_8c_source.html>`__)

Description
-----------

|tbc|


======================================================================
## Interlock Driver
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/v1.5.0/docs/software/modules/driver/interlock/interlock.rst
======================================================================

.. include:: ./../../../../macros.txt
.. include:: ./../../../../units.txt

.. _INTERLOCK:

Interlock
=========

Module Files
------------

Driver
^^^^^^

- ``src/app/driver/interlock/interlock.c`` (`API <../../../../_static/doxygen/src/html/interlock_8c.html>`__, `source <../../../../_static/doxygen/src/html/interlock_8c_source.html>`__)
- ``src/app/driver/interlock/interlock.h`` (`API <../../../../_static/doxygen/src/html/interlock_8h.html>`__, `source <../../../../_static/doxygen/src/html/interlock_8h_source.html>`__)

Configuration
^^^^^^^^^^^^^

- ``src/app/driver/config/interlock_cfg.c`` (`API <../../../../_static/doxygen/src/html/interlock__cfg_8c.html>`__, `source <../../../../_static/doxygen/src/html/interlock__cfg_8c_source.html>`__)
- ``src/app/driver/config/interlock_cfg.h`` (`API <../../../../_static/doxygen/src/html/interlock__cfg_8h.html>`__, `source <../../../../_static/doxygen/src/html/interlock__cfg_8h_source.html>`__)

Unit Test
^^^^^^^^^

- ``tests/unit/app/driver/interlock/test_interlock.c`` (`API <../../../../_static/doxygen/tests/html/test__interlock_8c.html>`__, `source <../../../../_static/doxygen/tests/html/test__interlock_8c_source.html>`__)

Description
-----------

.. graphviz:: interlock-schematic.dot
    :caption: Simplified schematic of the interlock circuit
    :name: interlock-circuit-simplified

The purpose of the interlock circuit is that the embedded software can
recognize that an external safety circuit has been opened.
This is achieved through a monitor current that is supplied to an external
connector.
The application expects that the rest of the safety system closes this path
when it is working as expected.
Typically, this is used with emergency stop switches or similar devices.
A simplified schematic of the interlock circuit is shown in
:numref:`interlock-circuit-simplified`.

Circuit description
^^^^^^^^^^^^^^^^^^^

The interlock circuit consists of a main path that is continuously supplied by
the static power supply of the |master|.
In :numref:`interlock-circuit-simplified` this is called
``static low-power supply``.
This supply does not have to be enabled and is powered by the 5V rail of the
peripheral supply.

The interlock is closed through the connector that makes the external
connection of ``interlock connector high`` with ``interlock connector low``.

As a diagnostic measure, the ``low-side current sense`` allows to monitor the
current on the low-side of the interlock connector.
The monitoring circuit scales 0mA to 100mA from 0V to 4V with a linear relation.

For the case that additional diagnostic features are enabled, the
``low-side current regulation`` limits the low-side current to 50mA.

As a last point in the measurement chain, a ``low-side current threshold``
comparator circuit, pulls a pin low in the case that the threshold of 10mA
interlock current is surpassed.
This is the main detection method of detecting a closed interlock.

Additional diagnostic features consist of the voltage measurements of the high
and low pins of the external interlock connector.
Moreover, dedicated current measurements at the low- and high-side of the
interlock connector increase the diagnostic possibilities.

The ``high-side voltage sense`` and the ``low-side voltage sense`` allow the
measurement of the voltages of the respective interlock connector pins.
Together with the low-side current sense circuit this allows an estimation of
the resistance of the external part of the interlock.
All voltages are measured using a resistor divider consisting of a 5k6 ohm and
a 3k9 ohm resistor.

An additional switchable power supply imprints a higher current on the
interlock path to increase the robustness of the interlock. This current can
be measured using the ``high-side current sense`` measurement.

The measurements of voltage and current on both high-side and low-side can be
used for checking the plausibility of measured values.

Software description
^^^^^^^^^^^^^^^^^^^^

The interlock state is read via a feedback input pin. If this pin is low,
then the interlock is closed. If the pin is high, the interlock is
open.

The feedback is checked in the interlock state machine. It reports an error
via the ``DIAG`` module if the interlock is open.

The interlock feedback can be deactivated via the define
``BS_IGNORE_INTERLOCK_FEEDBACK``. If set to ``true``, the feedback function
will always return ``ILCK_SWITCH_ON``.

In addition to the feedback pins, the ADC inputs of the MCU also monitor the
voltages and currents described in the section `Circuit description`_.
Currently, these readings are only stored in the database
(:numref:`DATABASE_MODULE`).
They can be used for further diagnostics.
