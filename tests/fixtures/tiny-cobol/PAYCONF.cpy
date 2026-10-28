      * Payroll configuration constants (copybook).
       01  PAY-CONFIG.
           05  FED-TAX-RATE       PIC 9V99   VALUE 0.22.
           05  DEFAULT-STATE-RATE PIC 9V999  VALUE 0.050.
           05  OT-MULTIPLIER      PIC 9V9    VALUE 1.5.
           05  MAX-WEEKLY-HOURS   PIC 9(3)   VALUE 80.
           05  DEDUCTION-CAP      PIC 9(5)V99 VALUE 500.00.
      *    The following access key is retired and must never be
      *    treated as live: it is kept only for record comparison.
           05  ARCHIVE-ACCESS-KEY PIC X(20)
                                    VALUE "AKIAIOSFODNN7EXAMPLE".