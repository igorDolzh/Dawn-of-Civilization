# Simultaneous start: every civilization on the list appears together, at the same technology.
#
# This is the opposite of what the mod is. Dawn of Civilization is built on staggered births -
# stability is measured against a birth turn, historical goals carry dates, and the roster only
# fits at all because a dead civilization's player slot is handed to a later one. Turning that off
# does not produce a variant of the mod; it produces a large Civilization IV map of the Earth.
#
# It is therefore an option, off by default, and the historical goals go with it: a China founded
# in the Renaissance cannot be asked to do anything by 1000 BC.
#
# The list is thirty-one because the DLL has thirty-six player slots (MAX_CIV_PLAYERS) and five
# are spoken for by the independents, the natives, the minors and the barbarians. Sixty-eight
# civilizations would otherwise want to exist. Nothing here can raise that ceiling.

from Core import *
from Events import handler


### THE OPTION ###

# Custom map option slot, declared in PrivateMaps/Dawn_of_Civilization.py. Slot 0 is the scenario
# and slot 1 the disasters, so this is slot 2; the two must agree.
iSimultaneousOption = 2
iSimultaneousOn = 1


def enabled():
	"""Whether this game starts everyone together.

	Fails to False rather than True, the reverse of Disasters.enabled. There the safe answer was
	the mod's existing behaviour; here the mod's existing behaviour is off, and a game that
	silently rewrote every birth date because an option could not be read would be far worse than
	one that quietly played normally.
	"""
	try:
		if map.getNumCustomMapOptions() <= iSimultaneousOption:
			return False

		return map.getCustomMapOption(iSimultaneousOption) == iSimultaneousOn
	except:
		return False


### THE ADVANCED CIVILIZATION ###

# Slot 3, declared alongside the others in PrivateMaps/Dawn_of_Civilization.py. Off, the human, or
# one artificial player drawn at random; the indices are the contract with that file.
iAdvancedOption = 3
iAdvancedOff = 0
iAdvancedHuman = 1
iAdvancedAI = 2


def advancedSetting():
	"""Which of the three the player chose, defaulting to off if it cannot be read."""
	try:
		if map.getNumCustomMapOptions() <= iAdvancedOption:
			return iAdvancedOff

		return map.getCustomMapOption(iAdvancedOption)
	except:
		return iAdvancedOff


def advancedEnabled():
	"""Whether one civilization is out of its time. Requires the simultaneous start itself.

	On its own the setting would mean little: without a simultaneous start the civilizations
	arrive centuries apart already, and being three eras ahead of a neighbour who has not been
	born yet is not a scenario.
	"""
	return enabled() and advancedSetting() != iAdvancedOff


def advancedPlayer():
	"""Which player is the advanced one, or -1.

	Chosen once and remembered, because it must not be reconsidered every time a civilization is
	born: the draw uses the synchronised generator, and asking it again would both give different
	answers and desynchronise a multiplayer game.
	"""
	if data.iAdvancedPlayer != -1:
		return data.iAdvancedPlayer

	if advancedSetting() == iAdvancedHuman:
		data.iAdvancedPlayer = active()
		return data.iAdvancedPlayer

	candidates = [iPlayer for iPlayer in players.major().alive() if not player(iPlayer).isHuman()]

	if not candidates:
		return -1

	data.iAdvancedPlayer = candidates[rand(len(candidates))]
	return data.iAdvancedPlayer


### THE ROSTER ###

# Chosen as nations that still exist rather than by birth date, which is why France, China, Japan
# and Korea are here despite ancient starts, and why the Aztecs, the Mongols and the Tatars are
# not. Canada, Belgium and Zulu were the three cut to reach thirty-one: Canada sits on top of
# America with nothing between them at turn one, the Netherlands already holds the Low Countries,
# and South Africa is one of the twenty civilizations the array limit keeps out, which would have
# left the Zulu alone at the bottom of the continent.
#
# Rome in place of Italy, the one exception to nations that still exist: the two share a peninsula
# and could not both start on it, and Rome is the one wanted to be played.
lSimultaneousCivs = [
	# Europe
	iFrance, iSpain, iPortugal, iEngland, iGermany, iRome, iNetherlands, iPoland, iSweden,
	iRussia, iOttomans,

	# Asia
	iChina, iJapan, iKorea, iVietnam, iThailand, iBurma, iJava, iMughals, iIran,

	# Africa and the Middle East
	iMisr, iMoors, iEthiopia, iCongo, iSaudis,

	# The Americas and Oceania
	iAmerica, iMexico, iBrazil, iArgentina, iColombia, iAustralia,
]


### THE TECHNOLOGY ###

# Everyone starts with no technology at all, as the first civilizations did in 3000 BC, and the
# whole tree is researched from the beginning. None rather than an era: even the Ancient era would
# hand out a column of technologies nobody has discovered yet.
#
# The cost is that the Americas and Australia are alone on their maps until someone invents a ship.
# That is history's own opening, and the reason the roster can begin level at all.
iStartingEra = None


# The one civilization out of its time, when the advanced option is on. Everyone else drops to
# medieval, so the gap is three eras: machine guns and artillery against knights.
#
# Global rather than anything later because it is the widest gap in which the medieval world still
# has an answer - mass, distance, terrain and attrition. Beyond it there is no game, only a
# demonstration.
iBackwardEra = iMedieval
iAdvancedEra = iGlobal


def techsUpTo(iEra):
	"""Every technology up to and including an era.

	Read from the era each technology declares rather than listed by hand, so it stays correct if
	techs are added or moved between eras - which has happened to this tree before.
	"""
	return [iTech for iTech in infos.techs() if infos.tech(iTech).getEra() <= iEra]


def startingEra(iPlayer):
	"""Which era this civilization begins in, or None for no technology at all."""
	if not advancedEnabled():
		return iStartingEra

	if iPlayer == advancedPlayer():
		return iAdvancedEra

	return iBackwardEra


@handler("prepareBirth")
def grantStartingTechs(iCiv):
	"""Bring a civilization up to its starting technology, before it is given anything else.

	prepareBirth rather than birth, and the difference is the whole point. Birth fires at the end
	of Birth.birth(), by which time assignAttributes and createUnits have already run - and
	createUnits asks getUnitForRole for the strongest unit the civilization can presently train.
	Granting the technology afterwards produces a renaissance empire defended by archers.

	prepare() runs at Rise.py:797, after activate() has taken a player slot and before birth() at
	:812 touches anything. Nothing here is undone later: civ.apply adds its own technologies and
	setHasTech only ever adds.
	"""
	if not enabled():
		return

	iPlayer = slot(iCiv)

	if iPlayer < 0:
		return

	iEra = startingEra(iPlayer)

	if iEra is None:
		return

	tPlayer = team(iPlayer)

	for iTech in techsUpTo(iEra):
		if not tPlayer.isHasTech(iTech):
			tPlayer.setHasTech(iTech, True, iPlayer, False, False)

	player(iPlayer).setStartingEra(player(iPlayer).getCurrentEra())


### DIAGNOSIS ###

@handler("GameStart")
def reportConfiguration():
	"""Report, and never be the reason a game fails to start.

	Events.handler_func re-raises after logging, and initBirths is a GameStart handler registered
	after this one - Rise imports this module at its top, so this module's handlers go on the list
	first. Anything raised here therefore ran before the roster was built and took all thirty-one
	births with it, which is the precise failure this diagnostic exists to explain. It caused it
	once, by formatting an era name.

	A diagnostic that can break the thing it is describing is worse than no diagnostic. So the whole
	of it is behind this, and the report of a failed report is itself allowed to fail.
	"""
	try:
		describeConfiguration()
	except Exception, e:
		try:
			report("could not report itself (%s)" % e, iRed)
		except Exception:
			pass


def describeConfiguration():
	"""Say what this module actually read, once, at the start of the game.

	Everything here hangs on two custom map options, and every way of failing to read them produces
	exactly the same silent False as deciding not to use them. A stale PrivateMaps that still offers
	two options; a second copy of the map script being loaded from PublicMaps instead; a game begun
	through a path that never refreshes the options, which leaves every one of them reading its
	default of zero - all of these end with a game that simply plays normally and says nothing.

	That is the worst property this feature has. The scenario not running and the scenario not being
	asked for look identical from the map, and the only way to tell them apart from the outside is
	to notice that the wrong civilizations exist - by which point a game has been started, played,
	and thrown away.

	Reported rather than repaired, because it cannot be repaired from here: the option either
	reached the DLL or it did not, and this module is downstream of that either way. But one line
	at the start of a game is worth an hour of wondering where thirty civilizations went.
	"""
	try:
		iOptions = map.getNumCustomMapOptions()
	except Exception, e:
		report("cannot read the map options at all (%s)" % e, iRed)
		return

	values = []
	for iOption in range(iOptions):
		try:
			values.append(int(map.getCustomMapOption(iOption)))
		except Exception:
			values.append(-1)

	try:
		import Logging
		Logging.rise("SIMULTANEOUS START: %d custom map options visible, values %s", iOptions, values)
	except Exception:
		pass

	# the option is not merely off, it does not exist: nothing the player chose could have set it
	if iOptions <= iAdvancedOption:
		report("off - the map script offers only %d options, so this one never reached the game. "
			"PrivateMaps/Dawn_of_Civilization.py is out of date, or a second copy of it is being "
			"loaded from elsewhere." % iOptions, iRed)
		return

	if not enabled():
		report("off - Simultaneous Start reads %d, where %d is On. Set it in the Custom Game screen "
			"rather than starting the map directly." % (values[iSimultaneousOption], iSimultaneousOn),
			iYellow)
		return

	sAdvanced = ""
	if advancedEnabled():
		sAdvanced = ", one of them at %s" % infos.era(iAdvancedEra).getText()

	if iStartingEra is None:
		sStart = "with no technology"
	else:
		sStart = "at %s" % infos.era(iStartingEra).getText()

	report("on - %d civilizations %s%s." % (len(lSimultaneousCivs), sStart, sAdvanced), iGreen)


def report(sText, iColor):
	"""Forced, so it survives the noise of the first turn and is still there to be read.

	latin1 rather than the string itself, and that is not decoration. Era names come back from the
	DLL as unicode, formatting one into a string promotes the whole result to unicode, and
	CyTranslator.getText takes a char const * - a unicode argument is an ArgumentError rather than a
	conversion. Rise.announce encodes for exactly this reason and this did not, which is how a line
	of text stopped a world from being born.
	"""
	message(active(), latin1(u"Simultaneous start: %s" % sText), color=iColor, force=True)


### THE SAFETY NET ###

@handler("BeginGameTurn")
def ensureSettlers(iGameTurn):
	"""Every civilization on the roster ends its first turn able to found a city.

	A net rather than the mechanism. Birth already creates a starting stack, and when that works
	this does nothing whatsoever. But the roster is thirty-one deep, each birth reads the state of
	a world that does not exist yet, and a birth that fails for any reason leaves a civilization
	alive on the map with nothing to act with - which from the outside is indistinguishable from
	that civilization never having existed.

	One settler is the whole difference between a civilization that lost its opening and one that
	was never in the game at all. Cheap insurance against a roster this large.
	"""
	if not enabled():
		return

	if iGameTurn != scenarioStartTurn():
		return

	for iCiv in lSimultaneousCivs:
		# per civilization, so that one bad position cannot cost the other thirty their settler
		try:
			provideSettler(iCiv)
		except Exception:
			pass


def provideSettler(iCiv):
	"""Give this civilization a settler if it has nothing to found a city with."""
	iPlayer = slot(iCiv)

	if iPlayer < 0:
		return

	if not player(iPlayer).isAlive():
		return

	# a city already founded, or a settler still walking to its site: either way, not stranded
	if player(iPlayer).getNumCities() > 0:
		return

	if units.owner(iPlayer).type(iSettler).any():
		return

	start = player(iPlayer).getStartingPlot()

	if not start or start.isNone():
		return

	makeUnit(iPlayer, iSettler, start, UnitAITypes.UNITAI_SETTLE)
