      * Employee master record layout (copybook).
       01  EMP-RECORD.
           05  EMP-ID             PIC 9(6).
           05  EMP-SSN            PIC 9(9).
           05  EMP-LAST-NAME      PIC X(20).
           05  EMP-FIRST-NAME     PIC X(15).
           05  EMP-HIRE-DATE      PIC 9(8).
           05  EMP-TERM-DATE      PIC 9(8).
           05  EMP-HOURLY-RATE    PIC 9(3)V99.
           05  EMP-HOURS-WORKED   PIC 9(3)V99.
           05  EMP-STATE          PIC XX.
           05  EMP-STATUS         PIC X.
               88  EMP-ACTIVE     VALUE "A".
               88  EMP-TERMINATED VALUE "T".