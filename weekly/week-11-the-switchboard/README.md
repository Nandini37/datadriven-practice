# Week 11: The Switchboard

*A phone company bills from the records its switches write. 2 generations of switch write them, and billing needs 1 row per call.*

[The Gauntlet on DataDriven](https://datadriven.io/community/week-11)

You're a data engineer at a phone company. Every call a customer places leaves a record on the switch that carried it: who called whom, when, and how the call ended. A collection job logs each record as 1 JSON line, and billing needs 1 clean row per call from that log. Write the code that turns the log into that table.

## Result

| | |
|---|---|
| Score | 0.8804 |
| Rank | #4 of 8, top 50% |
| Points | +40 |
| Records recovered | 796,578 of 811,936 |
| Work per record | 1.1x median |
| Statements | 294 |
| Scored | 2026-11-29 |

## Columns

| Column | Correct | Wrong | Missed |
|---|---:|---:|---:|
| `talk_s` | 86% | 67,653 | 49,575 |
| `outcome` | 87% | 88,614 | 15,358 |
| `connected_at` | 91% | 0 | 73,921 |
| `callee` | 92% | 0 | 62,256 |
| `caller` | 93% | 0 | 53,513 |
| `call_id` | 98% | 0 | 15,358 |

## What the stream held

Every condition in the data, ordered by what it cost. "Handled" means its records came through about as well as the rest of the run.

| Condition | Of stream | Recovered | Handled |
|---|---:|---:|:---:|
| 10 digit national numbers | 17.9% | 78% | no |
| Local time with an offset | 17.9% | 78% | no |
| The cause as text | 18.4% | 82% | no |
| Only billsec, no start of talk | 6.0% | 47% | no |
| Key order changes | 30.0% | 91% | yes |
| Digits with no + | 38.1% | 92% | yes |
| Times as YYMMDDhhmmss | 38.1% | 92% | yes |
| MOC under another name | 3.9% | 46% | no |
| Zero for a time that never was | 10.2% | 86% | no |
| An F after the last digit | 5.8% | 78% | no |
| Mediation bookkeeping fields | 10.0% | 91% | yes |
| A long call closed in parts | 18.3% | 87% | yes |
| SIP and tel addresses | 6.4% | 90% | yes |
| 7 digit dialing next door | 1.7% | 64% | no |
| 011 or 00 in front | 4.1% | 84% | no |
| Spaces and brackets | 17.7% | 96% | yes |
| Times in other formats | 4.6% | 91% | yes |
| Cut off in the middle | 3.7% | 91% | yes |
| The same record twice | 3.0% | 91% | yes |
| The calling line withheld | 3.0% | 93% | yes |
| An extension after it | 2.3% | 92% | yes |
| 911, 411 and star codes | 1.3% | 92% | yes |
| A routing number tacked on | 2.4% | 98% | yes |
| A (0) in the number | 1.7% | 97% | yes |

### Why these happen

**10 digit national numbers.** The older software release logs a number as the subscriber dialed it. Inside the US that is 10 digits, sometimes behind a 1, with whatever brackets and dashes the phone sent.

**Local time with an offset.** The older release stamps records in the switch's own zone with its offset. The instant is exact, but its date and hour are not the UTC ones.

**The cause as text.** The release cause is a Q.850 number on a circuit switch, a Reason value on a SIP one (Q.850;cause=17) and, in the older release, the standard's own name for it: USER_BUSY, NO_USER_RESPONSE, NORMAL_CLEARING.

**Only billsec, no start of talk.** The older release logs when a call started and ended, the total duration, and billsec: the seconds from pickup to hangup. The duration includes the ringing, so the pickup is the end less the billed seconds, never the start.

**Key order changes.** JSON objects are unordered, and mediation builds them from a map. Key order carries no meaning and should never be relied on.

**Digits with no +.** A circuit switch stores a number as digits, country code first. The + is a convention of writing, not something a switch dials.

**Times as YYMMDDhhmmss.** Circuit switches write the compact timestamp of the mobile charging standards: 2 digits each for year, month, day, hour, minute and second in the switch's own zone, then the zone's offset.

**MOC under another name.** MOC is mediation's short name for a mobile originated call. A switch whose export was never mapped keeps the charging standard's own names, moCallRecord or mobileOriginatedCall, or its own casing. Its texts are moSMSRecord, which starts the same way and is not a call.

**Zero for a time that never was.** Several switch platforms write a connect time of 0 for a call nobody picked up, and each formatter downstream turns nothing into its own first moment: 1 January 1970, year 0001, a row of zeros, a dash. Read as a time, it makes a call that never happened into one that lasted 56 years.

**An F after the last digit.** Circuit switches store a number 2 digits to a byte. An odd count of digits leaves half a byte over, filled with hex F, and a decoder that does not strip the filler prints it.

**Mediation bookkeeping fields.** Mediation adds its own collection time, file name and sequence markers. They describe how the record travelled, not the call, and do not belong in the table.

**A long call closed in parts.** Each part is a line of its own, under the call's id. The row is not finished until the last part is in, and the parts do not always come in order.

**SIP and tel addresses.** On an IP network a number travels as an address: sip:+14155550132@host;user=phone, or tel:+1-415-555-0132, often with a display name in front. The number is the user part, and the host has digits of its own.

**7 digit dialing next door.** Where the phone company still allows it, a neighbour is dialed with 7 digits and the switch fills in the caller's own area code. Logged as dialed, the number is whole only beside the caller's.

**011 or 00 in front.** A call abroad is dialed behind an exit code: 011 from North America, 00 from most of the rest of the world. Logged as dialed, the exit code sits where the + belongs, and it is not part of the number.

**Spaces and brackets.** Phones and directories format a number for people to read. The digits and the leading + are the number; the spaces, brackets, dots and dashes are not.

**Times in other formats.** Session border controllers export times the way their own software holds them: epoch counts in seconds or milliseconds, ISO 8601 with a fraction or with no punctuation at all, or the Date header of the call's own signalling (Mon, 02 Nov 2026 00:00:24 GMT). Every one is the same instant.

**Cut off in the middle.** A call that drops in a tunnel ends on a failure cause, but it was a call: someone picked up and time was used. The cause says how a call ended, not whether it happened.

**The same record twice.** A switch that restarts sends its last files again, and mediation collects them again. A part of a long call can come twice too, and counted twice it adds 15 minutes that nobody talked.

**The calling line withheld.** A caller who withholds the number arrives as a word, not a number: anonymous, Restricted, unavailable, or the address sip:anonymous@anonymous.invalid that the SIP privacy standard prescribes. There is no number to keep.

**An extension after it.** A PBX appends the extension it will dial after the call connects: x204, ;ext=204. It routes inside the building and is no part of the public number.

**911, 411 and star codes.** 911, 411, 611 and star codes are dialed like numbers and logged like numbers, but they are instructions to the local switch. They have no country code and no E.164 form.

**A routing number tacked on.** A number moved to another carrier keeps its digits, and the switch looks up the routing number of the carrier that serves it now and carries both: the dialed number, then ;npdi;rn= and 10 more digits. Only the part before the first semicolon is the number called.

**A (0) in the number.** Many countries dial a 0 before the area code at home and drop it from abroad, and people write both at once: +44 (0)20 7946 0018. The bracketed 0 is not dialed with the country code. Italy is the exception that keeps its 0, with no brackets, as part of the number.

Concepts exercised: pyArithmetic, pyBooleanOps, pyBreakContinue, pyClassBasic, pyClassMethods, pyCsvJson, pyDataTypes, pyDecorators, pyDictCreate, pyDictIterate, pyDictMethods, pyDunderMethods, pyExceptionTypes, pyForBasic, pyFrozensets, pyFuncDef, pyGuardClauses, pyIfElse, pyJsonHandling, pyListCreate, pyListModify, pyModules, pyRegex, pySetOperations, pySets, pySlicing, pyStringBasic, pyStringIndex, pyStringMethods, pyStringSplitJoin, pyTernary, pyTryExcept, pyTuples, pyTypeConversion, pyUnpacking, pyVariables

## Submission

The handler that was graded is in [`handler.py`](./handler.py).
