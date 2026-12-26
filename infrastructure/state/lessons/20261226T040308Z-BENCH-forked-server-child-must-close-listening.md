A forked server child must close the listening socket that it inherited, or the port stays open after the service stops.
