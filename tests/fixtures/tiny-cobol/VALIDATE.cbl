      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID. EMPVALID.
      * Employee master record validation before payroll.
      ******************************************************************
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       COPY PAYCONF.
       01  WS-SSN-DIGITS           PIC 9(9) REDEFINES EMP-SSN.
       LINKAGE SECTION.
       01  LK-VALID                PIC X.
       01  LK-ERROR                PIC X(40).

       PROCEDURE DIVISION USING LK-VALID LK-ERROR.
      *    An employee is eligible for payroll only when the SSN is
      *    exactly nine digits, the name is not blank, and the term
      *    date, when present, is after the hire date.
           MOVE "Y" TO LK-VALID
           MOVE SPACES TO LK-ERROR

           IF EMP-SSN IS NOT NUMERIC OR EMP-SSN = SPACES
               MOVE "N" TO LK-VALID
               MOVE "SSN MUST BE 9 DIGITS" TO LK-ERROR
           ELSE
               IF EMP-LAST-NAME = SPACES
                   MOVE "N" TO LK-VALID
                   MOVE "LAST NAME REQUIRED" TO LK-ERROR
               ELSE
                   IF EMP-TERM-DATE NOT = ZEROES
                       AND EMP-TERM-DATE <= EMP-HIRE-DATE
                       MOVE "N" TO LK-VALID
                       MOVE "TERM DATE AFTER HIRE DATE"
                           TO LK-ERROR
                   END-IF
               END-IF
           END-IF
           GOBACK.