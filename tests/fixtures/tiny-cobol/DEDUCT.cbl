      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID. DEDUCT.
      * Deduction code validation for payroll processing.
      ******************************************************************
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       COPY PAYCONF.
       LINKAGE SECTION.
       01  LK-DEDUCTION-CODE       PIC 9(2).
       01  LK-DEDUCTION-AMOUNT     PIC 9(5)V99.
       01  LK-ACCEPTED             PIC X.
       01  LK-REJECT-REASON        PIC X(30).

       PROCEDURE DIVISION USING LK-DEDUCTION-CODE
                                LK-DEDUCTION-AMOUNT
                                LK-ACCEPTED
                                LK-REJECT-REASON.
      *    Only deduction codes 01 through 05 are valid.
           IF LK-DEDUCTION-CODE < 1 OR LK-DEDUCTION-CODE > 5
               MOVE "N" TO LK-ACCEPTED
               MOVE "INVALID DEDUCTION CODE" TO LK-REJECT-REASON
           ELSE
      *        Health (01) and dental (02) deductions are pre-tax and
      *        must be a whole-dollar amount between 1 and 999.
               IF (LK-DEDUCTION-CODE = 1 OR LK-DEDUCTION-CODE = 2)
                   AND (LK-DEDUCTION-AMOUNT < 1 OR
                        LK-DEDUCTION-AMOUNT > 999)
                   MOVE "N" TO LK-ACCEPTED
                   MOVE "PRETAX AMOUNT OUT OF RANGE"
                       TO LK-REJECT-REASON
               ELSE
                   MOVE "Y" TO LK-ACCEPTED
                   MOVE SPACES TO LK-REJECT-REASON
               END-IF
           END-IF
           GOBACK.