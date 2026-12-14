_rimBridgeTimeoutMs is accepted only by tools that declare it; the client and the companion arg guard refuse it on any other tool, so a test of the server deadline uses the default 60 000 ms.
