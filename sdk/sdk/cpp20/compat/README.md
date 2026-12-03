# C++ platform compatibility headers

Add this directory before the SDK include directory when compiling. These
headers map the SDK's file-descriptor calls to the Microsoft C runtime on
Windows and forward to the system headers on POSIX systems. Protocol output
stays separate from diagnostics. Match execution uses Linux. Windows runtime
compatibility has not been verified.
