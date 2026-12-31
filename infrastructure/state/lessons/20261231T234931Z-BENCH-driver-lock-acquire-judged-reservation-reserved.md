driver_lock.acquire judged the reservation (.reserved) before the fence and took inside it, so a keep written between the two acts was ignored. A take that judges a record outside its fence judges the same record again inside the fence.
item: NONE
home: NONE
