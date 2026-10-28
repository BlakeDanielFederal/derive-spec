      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID. TESTPAY.
      * Unit test driver for payroll math. Lives in tests/ and must be
      * excluded from sharding by default (extraction reads production
      * code only).
      ******************************************************************
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       COPY PAYCONF.
       01  WS-RESULT              PIC 9(7)V99.

       PROCEDURE DIVISION.
       TEST-OVERTIME.
      *    50 hours at rate 10: 40*10 + 10*10*1.5 = 550
           COMPUTE WS-RESULT =
               (40 * 10) + ((50 - 40) * 10 * OT-MULTIPLIER)
           IF WS-RESULT NOT = 550
               DISPLAY "FAIL: overtime calc"
           END-IF
           STOP RUN.