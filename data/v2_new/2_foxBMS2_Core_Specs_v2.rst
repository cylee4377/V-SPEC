# foxBMS 2 Official Specification Modules



======================================================================
## BMS Application (State Machine & Failsafe)
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/master/docs/software/modules/application/bms/bms.rst
======================================================================

.. include:: ../../../../macros.txt
.. include:: ../../../../units.txt

.. _BMS_APPLICATION:

BMS
===

Module Files
------------

Driver
^^^^^^

- ``src/app/application/bms/bms.c``
- ``src/app/application/bms/bms.h``

Configuration
^^^^^^^^^^^^^

- ``src/app/application/config/bms_cfg.h``

Unit Test
^^^^^^^^^

- ``tests/unit/app/application/bms/test_bms.c``

Detailed Description
--------------------

The BMS module is the central control state machine of the battery system.
It monitors system conditions, handles state requests, and controls contactors
to transition the battery system between operating states.

Use of Validated Values
^^^^^^^^^^^^^^^^^^^^^^^

The BMS state machine is designed to run on validated measurement data.
Validated and derived values are prepared by the :ref:`BMS_VALUES_APPLICATION`
module which uses the :ref:`PLAUSIBILITY_APPLICATION` module for consistency
checks.
Plausibility (and redundancy, when enabled) are helper modules only.
They do not drive state transitions and do not actuate contactors or similar.
These control decisions remain solely in the BMS state machine.

In the task flow, values are updated before ``BMS_Trigger()`` is executed in
the |10ms-task|, minimizing delay between measurement evaluation and BMS
reaction.

State-machine behavior
^^^^^^^^^^^^^^^^^^^^^^

A finite state machine with two main states (**STANDBY** and **NORMAL**)
defines the BMS behaviour.
**STANDBY** corresponds to the state where all the contactors are open and
**NORMAL** corresponds to a state where the contactors are closed to allow
current flowing.
The transition between the main states is made in response to CAN requests read
from the data-exchange module (database).
The state machine transitions into an initializing state after start up and
waits until it is driven via CAN into **STANDBY**.
The BMS will automatically transition into **ERROR** state, once a malfunction
is detected within the battery system that could be potentially dangerous.
Additionally, the **ERROR** state prevents closing of the contactors and can
only be left, if the cause of failure has been removed and a **STANDBY**
request is sent to the state machine.
A simplified flow chart of the BMS state machine and the possible transitions
between the main states is depicted in the figure below.

.. figure:: ../../../../../build/docs/docs/software/modules/application/bms/bms-state-diagram.svg
   :alt: BMS state flow diagram
   :name: bms-state-diagram
   :width: 240px

   BMS state flow diagram

All diagnosis flags are transmitted via CAN, allowing the superior control
system to react accordingly.
Diagnosis entries with a severity of **Info** and **Warning** flags are
transmitted for information purpose only and no action is taken once a
parameter threshold is violated and the respective flag is raised.
In contrast, once a potentially hazardous situation is detected and an
**Error** flag is raised, the BMS will subsequently switch, with the configured
delay time to ERROR state and open the contactors.
As soon as an error condition is detected by the BMS, the BMS will signal this
the superimposed control system by setting **EmergencyShutoff** flag in CAN
message f_BmsState.

Safety behavior
^^^^^^^^^^^^^^^

Special attention must be paid to overcurrent errors when disconnecting the
battery system from the application, because of the imminent danger of
permanently welded contactors caused by erroneous switching actions.
The contacts of a contactor can be welded, when attempting to disconnect the
battery system while a current higher than the maximum break current of the
contactor is flowing and thus the battery system cannot be disconnected from
the application.
In the worst-case, this could lead to permanent damage or even destruction of
the battery system, in case the current cannot be interrupted or controlled.
To prevent this from happening in an over-current scenario the BMS waits until
the fuse of the battery system has been triggered and the current has been
interrupted.
Only then will the contactors be opened.
This guarantees a maximum of safety while trying to maximize the contactor
service life.

Interaction Summary
^^^^^^^^^^^^^^^^^^^

- BMS Values provides validated and derived values to the database.
- BMS reads these values and executes request handling and safety transitions.
- Plausibility contributes validity decisions used by BMS Values and therefore
  indirectly determines what the BMS state machine is allowed to trust.

Further Reading
---------------

- :ref:`BMS_VALUES_APPLICATION`
- :ref:`PLAUSIBILITY_APPLICATION`
- :ref:`REDUNDANCY_APPLICATION`



======================================================================
## CAN Communication Module
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/master/docs/software/modules/driver/can/can.rst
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

- ``src/app/driver/can/can.c``
- ``src/app/driver/can/can.h``
- ``src/app/driver/can/cbs/can_helper.c``
- ``src/app/driver/can/cbs/can_helper.h``

Configuration
^^^^^^^^^^^^^

- ``src/app/driver/can/cbs/rx/can_cbs_rx.h``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_afe_cell-temperatures.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_afe_cell-voltages.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_as_honeywell-bas6c-x00.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_cs_isabellenhuette-ivt-s.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_cs_lem-cab500.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_f_bms-state-request.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_f_debug.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_imd_bender-iso165c-info.c``
- ``src/app/driver/can/cbs/rx/can_cbs_rx_imd_bender-iso165c-response.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_crash-dump.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_crash-dump.h``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-build-configuration.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-build-configuration.h``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-identify-hardware.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-identify-hardware.h``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-response.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-response.h``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-unsupported-multiplexer-values.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_debug-unsupported-multiplexer-values.h``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_fatal-error.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_f_fatal-error.h``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_imd_bender-iso165c-request.c``
- ``src/app/driver/can/cbs/tx-async/can_cbs_tx_imd_bender-iso165c-request.h``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_cyclic.h``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_bms-state-details.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_bms-state.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_cell-temperatures.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_cell-voltages.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_pack-limits.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_pack-minimum-maximum-values.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_pack-state-estimation.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_pack-values-p0.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_pack-values-p1.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_string-minimum-maximum-values.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_string-state-estimation.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_string-state.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_string-values-p0.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_string-values-p1.c``
- ``src/app/driver/can/cbs/tx-cyclic/can_cbs_tx_f_sys-state.c``
- ``src/app/driver/config/can_cfg.c``
- ``src/app/driver/config/can_cfg.h``
- ``src/app/driver/config/can_cfg_rx-message-definitions.h``
- ``src/app/driver/config/can_cfg_rx.c``
- ``src/app/driver/config/can_cfg_tx-async-message-definitions.h``
- ``src/app/driver/config/can_cfg_tx-cyclic-message-definitions.h``
- ``src/app/driver/config/can_cfg_tx_cyclic.c``

Unit Test
^^^^^^^^^

- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_afe_cell-temperatures.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_afe_cell-voltages.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_as_honeywell-bas6c-x00.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_cs_isabellenhuette-ivt-s.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_cs_lem-cab500.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_f_bms-state-request.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_f_debug.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_imd_bender-iso165c-info.c``
- ``tests/unit/app/driver/can/cbs/rx/test_can_cbs_rx_imd_bender-iso165c-response.c``
- ``tests/unit/app/driver/can/cbs/test_can_helper.c``
- ``tests/unit/app/driver/can/cbs/tx-async/test_can_cbs_tx_f_crash-dump.c``
- ``tests/unit/app/driver/can/cbs/tx-async/test_can_cbs_tx_f_debug-build-configuration.c``
- ``tests/unit/app/driver/can/cbs/tx-async/test_can_cbs_tx_f_debug-identify-hardware.c``
- ``tests/unit/app/driver/can/cbs/tx-async/test_can_cbs_tx_f_debug-response.c``
- ``tests/unit/app/driver/can/cbs/tx-async/test_can_cbs_tx_f_debug-unsupported-multiplexer-values.c``
- ``tests/unit/app/driver/can/cbs/tx-async/test_can_cbs_tx_f_fatal-error.c``
- ``tests/unit/app/driver/can/cbs/tx-async/test_can_cbs_tx_imd_bender-iso165c-request.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_bms-state-details.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_bms-state.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_cell-temperatures.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_cell-temperatures_1-temp-sensor.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_cell-temperatures_3-temp-sensors.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_cell-temperatures_4-temp-sensors.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_cell-temperatures_5-temp-sensors.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_cell-voltages.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_pack-limits.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_pack-minimum-maximum-values.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_pack-state-estimation.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_pack-values-p0.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_pack-values-p1.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_string-minimum-maximum-values.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_string-state-estimation.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_string-state.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_string-values-p0.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_string-values-p1.c``
- ``tests/unit/app/driver/can/cbs/tx-cyclic/test_can_cbs_tx_f_sys-state.c``
- ``tests/unit/app/driver/can/test_can.c``
- ``tests/unit/app/driver/can/test_can_1.c``
- ``tests/unit/app/driver/can/test_can_2.c``
- ``tests/unit/app/driver/can/test_can_can_message_notification.c``
- ``tests/unit/app/driver/config/test_can_cfg.c``
- ``tests/unit/app/driver/config/test_can_cfg_rx.c``
- ``tests/unit/app/driver/config/test_can_cfg_tx_cyclic.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_can.c``
- ``tests/unit/support/test_can_mpu_prototype_queue_create_stub.h``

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

The function ``CAN_PeriodicTransmit()`` is called every 10ms by the
|10ms-task|.
It parses all the elements of ``can_txMessages[]``.
If the time has been reached to send the messages, the corresponding callback
function is called.

The message is then sent with the function ``CAN_DataSend()``.
The function ``CAN_DataSend()`` can also be used to send a CAN message directly
anywhere else in the code.

If all mailboxes on the CAN are full when the message is sent, it cannot be
transmitted.
In this case, it will be stored in the queue ``ftsk_canTxUnsentMessagesQueue``.
With the next call of the function ``CAN_PeriodicTransmit()``, the unsent
messages will be pulled from this queue and resent with the function
``CAN_DataSend()``.

Messages to receive
^^^^^^^^^^^^^^^^^^^

The received message parameters are:

- CAN ID of message to be received.
- data length code, number of bytes to receive.
  Default 8, maximum 8.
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
``CAN_RxInterrupt()``.
The message received is sent to the queue.
The function ``CAN_ReadRxBuffer()`` is called every 1ms by the |1ms-task|.
For each element in the queue, it checks if the CAN message ID matches
an ID of the RX message list ``can_rxMessages[]``.
If this is the case, the corresponding callback function is called.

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

Configuration in |ti-halcogen|
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

64 messages boxes are available for each CAN interface. 32 of them are
configured as transmit message boxes, the other half as receive message boxes
(with |ti-halcogen|), so the macro ``CAN_NR_OF_TX_MESSAGE_BOX`` is set to 32.
It must be adapted if the number of transmit message boxes is changed.

Unfortunately, using |ti-halcogen|, only the complete CAN interface and not the
individual message boxes can be configured if standard or extended identifiers
shall be used.

For this reason, four receive mailboxes (mailboxes 61-64) are hard-coded during
the initialization and overwrite the respective |ti-halcogen| configuration for
these mailboxes.
The mailboxes are configured to receive all CAN messages
with an extended 29-bit identifier. This configuration is done in function
``CAN_ConfigureRxMailboxesForExtendedIdentifiers()``

Configuration errors in |ti-halcogen|
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Using the CAN1 mailbox 42
-------------------------

Additionally, there is a bug in |ti-halcogen| regarding the CAN1 mailbox 42 as
described in :ref:`TI_HALCOGEN_TOOL`.
The missing configuration for this mailbox is also done in function
``CAN_ConfigureRxMailboxesForExtendedIdentifiers()``.
Mailbox 42 is configured to receive all CAN messages with a standard 11-bit
identifier.

Using the CAN4 interface
------------------------

If the CAN Module should be extended to the CAN4 interface, a workaround for a
bug in |ti-halcogen| has to be applied.
For details, please refer to :ref:`TI_HALCOGEN_TOOL`.

Callback definition
^^^^^^^^^^^^^^^^^^^

If a new file is needed for a new callback, it must be added in the
directory ``./src/app/driver/can/cbs``.
The corresponding header is the file ``can_cbs.h`` in the same directory.
The new callback file must also be added to the ``wscript`` file in
``./src/app/driver``.
For instance, if the file ``can_my_callback.c`` is added, the line

.. code-block:: python

    source = [
      # ...
      "can/cbs/can_my_callback.c",
      # ...
    ]

must be added.



======================================================================
## Diagnostic Module (Diag)
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/master/docs/software/modules/engine/diag/diag.rst
======================================================================

.. include:: ../../../../macros.txt
.. include:: ../../../../units.txt

.. _DIAGNOSIS_ENGINE:

Diagnosis
=========

Module Files
------------

Driver
^^^^^^

- ``src/app/engine/diag/diag.c``
- ``src/app/engine/diag/diag.h``

Configuration
^^^^^^^^^^^^^

- ``src/app/engine/config/diag_cfg.c``
- ``src/app/engine/config/diag_cfg.h``
- ``src/app/engine/diag/cbs/diag_cbs_can.c``
- ``src/app/engine/diag/cbs/diag_cbs_contactor.c``
- ``src/app/engine/diag/cbs/diag_cbs_current.c``
- ``src/app/engine/diag/cbs/diag_cbs_current-sensor.c``
- ``src/app/engine/diag/cbs/diag_cbs_deep-discharge.c``
- ``src/app/engine/diag/cbs/diag_cbs_dummy.c``
- ``src/app/engine/diag/cbs/diag_cbs_interlock.c``
- ``src/app/engine/diag/cbs/diag_cbs_afe.c``
- ``src/app/engine/diag/cbs/diag_cbs_plausibility.c``
- ``src/app/engine/diag/cbs/diag_cbs_power-measurement.c``
- ``src/app/engine/diag/cbs/diag_cbs_sbc.c``
- ``src/app/engine/diag/cbs/diag_cbs_sys-mon.c``
- ``src/app/engine/diag/cbs/diag_cbs_temperature.c``
- ``src/app/engine/diag/cbs/diag_cbs_voltage.c``
- ``src/app/engine/diag/cbs/diag_cbs_aerosol-sensor.c``

Unit Test
^^^^^^^^^

- ``tests/unit/app/engine/config/test_diag_cfg.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_aerosol-sensor.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_afe.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_can.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_contactor.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_current.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_current-sensor.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_deep-discharge.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_dummy.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_interlock.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_plausibility.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_power-measurement.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_sbc.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_sys-mon.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_temperature.c``
- ``tests/unit/app/engine/diag/cbs/test_diag_cbs_voltage.c``
- ``tests/unit/app/engine/diag/test_diag.c``

Detailed Description
--------------------

A detailed description on how to use the diagnosis module can be found in
:ref:`HOW_TO_USE_THE_DIAGNOSIS_ENGINE`.

The diagnosis module is implemented as a central table
``diag_diagnosisIdConfiguration`` that maps the entries of ``DIAG_ID_e`` to
callbacks.

A configurable debounce counter is implemented for the monitoring of all
diagnosis entries, to avoid unintentional jitter of fault/good conditions.
The individual configuration for each monitored parameter is responsible if and
how the BMS reacts on a violation of the limit value.
The following parameters have to be configured for the individual warnings and
errors:

- The **Response time/Threshold** for which the error condition needs to be
  present permanently before the according flag is set.
  The flag may be configured to raise on the first occurrence or after multiple
  violations in order to avoid false alarms, e.g. resulting from short-term
  current peaks.
- The BMS decides depending on the configured **Severity** how a raised flag is
  treated.
  Flags can be either configured with a **Info**, **Warning** or a **Fatal
  Error** severity.
  An informative or warning flag will result in no direct action from the BMS,
  whereas an error flag will lead to an opening of the contactors.
- The configured **Delay time** defines the time between raising an error flag
  and switching the BMS to **Error State**, i.e., that means an opening of the
  contactors.

Whenever the diagnosis handler is called in the application code, the
diagnosis module selects based on its configuration table the appropriate
callback if the threshold level is reached or reset again.
It is in the responsibility of the callback to handle the reported issue, in
addition to the raised/cleared flag in the diagnosis module.

In most implementations the callback sets according to the reported issue a
flag in the database for convenient use of error conditions.
An example is the CAN module that reports set error conditions from the
relevant tables in the database.
These entries are set from the callbacks of the diagnosis module.

In addition to the callbacks, several parameters of the occurring issue can be
set.
As an example the table configures whether an diagnosis entry has a fatal
severity.
The diagnosis module makes convenience functions available that allows
scanning for fatal errors in order to react on any of these issues.



======================================================================
## Contactor Control
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/master/docs/software/modules/driver/contactor/contactor.rst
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

- ``src/app/driver/contactor/contactor.c``
- ``src/app/driver/contactor/contactor.h``

Configuration
^^^^^^^^^^^^^

- ``src/app/driver/config/contactor_cfg.c``
- ``src/app/driver/config/contactor_cfg.h``

A how-to for the configuration of the contactor module can be found in
:ref:`HOW_TO_USE_THE_CONTACTOR_DRIVER`.

Unit Test
^^^^^^^^^

- ``tests/unit/app/driver/contactor/test_contactor.c``
- ``tests/unit/app/driver/config/test_contactor_cfg.c``

Description
-----------

The contactor module provides a high-level interface to control configured
contactors and to evaluate their feedback state.

The runtime state of all contactors is stored in the central configuration
registry ``cont_contactorStates`` (configured in ``contactor_cfg.c``).
Each entry contains:

- requested/set state,
- feedback state,
- feedback type,
- string assignment,
- contactor type (plus, minus, precharge),
- SPS channel mapping,
- preferred current-breaking direction.

Switching Interface
^^^^^^^^^^^^^^^^^^^

The module offers per-string switching functions:

- ``CONT_CloseContactor()`` / ``CONT_OpenContactor()`` for explicit contactor
  types,
- ``CONT_ClosePrecharge()`` / ``CONT_OpenPrecharge()`` for precharge handling,
- ``CONT_OpenAllPrechargeContactors()`` and ``CONT_OpenAllContactors()`` for
  global safe-state opening.

Requests are forwarded to the SPS driver through
``SPS_RequestContactorState()`` while the set state in the registry is
updated accordingly.

Feedback Handling and Diagnostics
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``CONT_CheckFeedback()`` updates feedback for all configured contactors and
checks set state versus feedback state.
Depending on the configured feedback type, feedback is derived from:

- no dedicated feedback (assume requested state),
- SPS current-based feedback,
- SPS digital feedback via normally-open pin logic,
- SPS digital feedback via normally-closed pin logic.

For each configured contactor type, corresponding DIAG events are reported
based on match/mismatch between set and feedback state.

Initialization
^^^^^^^^^^^^^^

``CONT_Initialize()`` validates configuration consistency, including SPS channel
range checks and channel affiliation checks for all registered contactors.



======================================================================
## Interlock Monitoring
Source: https://raw.githubusercontent.com/foxBMS/foxbms-2/master/docs/software/modules/driver/interlock/interlock.rst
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

- ``src/app/driver/interlock/interlock.c``
- ``src/app/driver/interlock/interlock.h``

Configuration
^^^^^^^^^^^^^

- ``src/app/driver/config/interlock_cfg.h``

Unit Test
^^^^^^^^^

- ``tests/unit/app/driver/interlock/test_interlock.c``

Description
-----------

.. figure:: ../../../../../build/docs/docs/software/modules/driver/interlock/interlock-schematic.svg
   :alt: Simplified schematic of the interlock circuit
   :name: interlock-circuit-simplified
   :width: 240px

   Simplified schematic of the interlock circuit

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
the static power supply of the |foxbms-bms-master|.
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
(:numref:`DATABASE_ENGINE`).
They can be used for further diagnostics.
