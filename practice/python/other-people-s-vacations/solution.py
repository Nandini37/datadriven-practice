def group_trips_by_destination(trips):
  totals = {}
  for trip in trips:
    dest = trip["destination"]
    days = trip["duration_days"]
    totals[dest] = totals.get(dest, 0) + days
  return totals
