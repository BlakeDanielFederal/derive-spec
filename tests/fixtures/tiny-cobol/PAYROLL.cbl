      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYROLL.
      * Weekly payroll calculation for hourly employees.
      ******************************************************************
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT EMP-FILE ASSIGN TO "EMPMAST.DAT"
               ORGANIZATION IS SEQUENTIAL.
           SELECT CHECK-FILE ASSIGN TO "PAYCHECK.DAT"
               ORGANIZATION IS SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  EMP-FILE.
       COPY EMPMAST.
       FD  CHECK-FILE.
       01  CHECK-RECORD.
           05  CHECK-EMP-ID        PIC 9(6).
           05  CHECK-GROSS-PAY     PIC 9(7)V99.
           05  CHECK-FED-TAX       PIC 9(5)V99.
           05  CHECK-NET-PAY       PIC 9(7)V99.

       WORKING-STORAGE SECTION.
       COPY PAYCONF.
       01  WS-EOF                  PIC X     VALUE "N".
       01  WS-GROSS-PAY            PIC 9(7)V99.
       01  WS-REG-PAY              PIC 9(7)V99.
       01  WS-OT-PAY               PIC 9(7)V99.

       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT EMP-FILE
           OPEN OUTPUT CHECK-FILE
           PERFORM UNTIL WS-EOF = "Y"
               READ EMP-FILE
                   AT END MOVE "Y" TO WS-EOF
                   NOT AT END PERFORM PROCESS-EMPLOYEE
               END-READ
           END-PERFORM
           CLOSE EMP-FILE CHECK-FILE
           STOP RUN.

       PROCESS-EMPLOYEE.
      *    Hours above 80 in one week are rejected, never paid.
           IF EMP-HOURS-WORKED <= 0 OR EMP-HOURS-WORKED > 80
               MOVE ZERO TO WS-GROSS-PAY
           ELSE
               IF EMP-HOURS-WORKED > 40
                   COMPUTE WS-REG-PAY = 40 * EMP-HOURLY-RATE
                   COMPUTE WS-OT-PAY =
                       (EMP-HOURS-WORKED - 40)
                       * EMP-HOURLY-RATE * OT-MULTIPLIER
               ELSE
                   COMPUTE WS-REG-PAY =
                       EMP-HOURS-WORKED * EMP-HOURLY-RATE
                   MOVE ZERO TO WS-OT-PAY
               END-IF
               COMPUTE WS-GROSS-PAY = WS-REG-PAY + WS-OT-PAY
           END-IF
           MOVE EMP-ID TO CHECK-EMP-ID
           MOVE WS-GROSS-PAY TO CHECK-GROSS-PAY
           PERFORM WRITE-CHECK.

       WRITE-CHECK.
           COMPUTE CHECK-FED-TAX ROUNDED =
               WS-GROSS-PAY * FED-TAX-RATE
           COMPUTE CHECK-NET-PAY ROUNDED =
               WS-GROSS-PAY - CHECK-FED-TAX
           WRITE CHECK-RECORD.