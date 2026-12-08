/*
 * Restore exact pre-M0 real-recorded FMOD Studio 2.03.15 engine & foley sound bank:
 *   - event:/Vehicles/BMW_M4_GT3_S58
 *   - event:/Vehicles/Apex_F1_26_V6Hybrid
 *   - event:/Vehicles/Porsche_911_GT3RS_Flat6
 *   - event:/Vehicles/SFX_ExhaustPop
 */
console.log("=== [RESTORE FMOD] REBUILDING ORIGINAL REAL-RECORDED 190E + ENGINESIM FOLEY MASTER.BANK ===");

studio.project.workspace.builtBanksOutputDirectory = "V:/VesperaStudio/Project/VesperaUE5/Content/FMOD";

var oldEvents = studio.project.model.Event.findInstances();
for (var eIdx = 0; eIdx < oldEvents.length; eIdx++) {
    studio.project.deleteObject(oldEvents[eIdx]);
}
var oldFolders = studio.project.model.EventFolder.findInstances();
for (var fIdx = 0; fIdx < oldFolders.length; fIdx++) {
    if (oldFolders[fIdx] !== studio.project.workspace.masterEventFolder) {
        studio.project.deleteObject(oldFolders[fIdx]);
    }
}

var allBanks = studio.project.model.Bank.findInstances();
var masterBank = null;
for (var i = 0; i < allBanks.length; i++) {
    if (allBanks[i].isMasterBank) { masterBank = allBanks[i]; break; }
}
if (!masterBank) {
    masterBank = studio.project.create("Bank");
    masterBank.name = "Master";
    masterBank.isMasterBank = true;
    masterBank.folder = studio.project.workspace.masterBankFolder;
}

var vehiclesFolder = studio.project.create("EventFolder");
vehiclesFolder.name = "Vehicles";
vehiclesFolder.folder = studio.project.workspace.masterEventFolder;

var carRoot   = "V:/VesperaStudio/FMODProjects/VesperaAudio/Assets/Vehicles/Car Engine/";
var bmwRoot   = "V:/VesperaStudio/FMODProjects/VesperaAudio/Assets/Vehicles/BMW_M4_GT3/";
var foleyRoot = "V:/VesperaStudio/FMODProjects/VesperaAudio/Assets/Foley/";

var assetCache = {};
var existingAudioFiles = studio.project.model.AudioFile.findInstances();
for (var ea = 0; ea < existingAudioFiles.length; ea++) {
    var apNorm = String(existingAudioFiles[ea].assetPath || "").replace(/\\/g, "/").toLowerCase();
    if (apNorm) assetCache[apNorm] = existingAudioFiles[ea];
}
function loadAsset(fullPath) {
    var normFull = fullPath.replace(/\\/g, "/");
    var idxAssets = normFull.toLowerCase().indexOf("/assets/");
    var relKey = (idxAssets >= 0) ? normFull.substring(idxAssets + 8).toLowerCase() : normFull.toLowerCase();
    if (assetCache[relKey]) return assetCache[relKey];
    var asset = studio.project.importAudioFile(normFull);
    assetCache[relKey] = asset;
    return asset;
}

var paramPresetCache = {};
var existingPresets = studio.project.model.ParameterPreset.findInstances();
for (var ep = 0; ep < existingPresets.length; ep++) {
    var pname = String(existingPresets[ep].name || "");
    if (pname && pname.indexOf("(2)") < 0 && !paramPresetCache[pname]) {
        paramPresetCache[pname] = existingPresets[ep];
    }
}
function addOrReuseParam(ev, name, minVal, maxVal, initVal) {
    var proxy;
    if (paramPresetCache[name]) {
        proxy = ev.addGameParameter(paramPresetCache[name]);
    } else {
        proxy = ev.addGameParameter({ name: name, type: studio.project.parameterType.User, min: minVal, max: maxVal });
        proxy.preset.initialValue = initVal;
        paramPresetCache[name] = proxy.preset;
    }
    return { proxy: proxy, proto: proxy.preset };
}

function addFade(sound, fin, fout) {
    if (fin > 0) sound.setFadeInCurve(fin, 1);
    if (fout > 0) sound.setFadeOutCurve(fout, 1);
}
function addCurvePoints(obj, prop, pObj, pts) {
    var aut = obj.addAutomator(prop);
    var c = aut.addAutomationCurve(pObj.proto);
    for (var i = 0; i < pts.length; i++) c.addAutomationPoint(pts[i][0], pts[i][1]);
}

var dynoLoops = [
    { file: "veh_car_engine_190E_01104.ogg", root: 1104 },
    { file: "veh_car_engine_190E_01560.ogg", root: 1560 },
    { file: "veh_car_engine_190E_01999.ogg", root: 1999 },
    { file: "veh_car_engine_190E_02549.ogg", root: 2549 },
    { file: "veh_car_engine_190E_02900.ogg", root: 2900 },
    { file: "veh_car_engine_190E_03472.ogg", root: 3472 },
    { file: "veh_car_engine_190E_03845.ogg", root: 3845 },
    { file: "veh_car_engine_190E_04329.ogg", root: 4329 },
    { file: "veh_car_engine_190E_04812.ogg", root: 4812 },
    { file: "veh_car_engine_190E_05845.ogg", root: 5845 },
    { file: "veh_car_engine_190E_06262.ogg", root: 6262 },
    { file: "veh_car_engine_190E_06723.ogg", root: 6723 }
];

var aTireScrub    = loadAsset(bmwRoot + "gt3_tire_scrub.wav");
var aWindRush     = loadAsset(foleyRoot + "foley_wind_rush.wav");
var aKerbRumble   = loadAsset(foleyRoot + "foley_kerb_rumble.wav");
var aWetSpray     = loadAsset(foleyRoot + "foley_wet_spray.wav");
var aExhaustPop   = loadAsset(foleyRoot + "foley_exhaust_pop.wav");
var aGearboxWhine = loadAsset(foleyRoot + "foley_gearbox_whine.wav");
var aGravelRattle = loadAsset(foleyRoot + "foley_gravel_rattle.wav");
var aF1Turbine    = loadAsset(foleyRoot + "layer_f1_turbine.wav");
var aPorscheItb   = loadAsset(foleyRoot + "layer_porsche_itb.wav");

function buildCarEvent(cfg) {
    var ev = studio.project.workspace.addEvent(cfg.name, true);
    ev.folder = vehiclesFolder;
    ev.automatableProperties.isPersistent = true;
    ev.automatableProperties.minimumDistance = 14.0;
    ev.automatableProperties.maximumDistance = 190.0;
    ev.automatableProperties.dopplerEnabled = true;
    ev.automatableProperties.dopplerScale = 100.0;
    ev.automatableProperties.maxVoices = 6;
    ev.relationships.banks.add(masterBank);

    var pRPM        = addOrReuseParam(ev, "RPM", 0.0, 15000.0, 1080.0);
    var pLoad       = addOrReuseParam(ev, "Load", -1.0, 1.0, 0.0);
    var pBoost      = addOrReuseParam(ev, "Boost", 0.0, 3.5, 0.0);
    var pGearboxKmh = addOrReuseParam(ev, "GearboxKmh", 0.0, 380.0, 0.0);
    var pTireSlip   = addOrReuseParam(ev, "TireSlip", 0.0, 1.0, 0.0);
    var pOcclusion  = addOrReuseParam(ev, "CockpitOcclusion", 0.0, 1.0, 0.0);
    var pKerb       = addOrReuseParam(ev, "KerbIntensity", 0.0, 1.0, 0.0);
    var pWetSpray   = addOrReuseParam(ev, "WetSpray", 0.0, 1.0, 0.0);
    var pGravel     = addOrReuseParam(ev, "GravelIntensity", 0.0, 1.0, 0.0);
    var pIsAI       = addOrReuseParam(ev, "IsAI", 0.0, 1.0, 0.0);

    var rpmTrack = ev.addGroupTrack("Engine_Dyno");
    var scale = cfg.rpmScale;
    for (var i = 0; i < dynoLoops.length; i++) {
        var r = dynoLoops[i].root * scale;
        var prevR = (i > 0) ? (dynoLoops[i - 1].root * scale) : 0.0;
        var nextR = (i + 1 < dynoLoops.length) ? (dynoLoops[i + 1].root * scale) : 15000.0;
        var start = (i === 0) ? 0.0 : prevR;
        var end   = (i + 1 === dynoLoops.length) ? 15000.0 : nextR;
        var len   = Math.max(200.0, end - start);
        var snd = rpmTrack.addSound(pRPM.proxy, "SingleSound", start, len);
        snd.audioFile = loadAsset(carRoot + dynoLoops[i].file);
        snd.looping = true;
        snd.volume = cfg.baseVol;
        snd.pitch = cfg.pitchShift;
        var mod = snd.addModulator("AutopitchModulator", "pitch");
        mod.root = r;
        addFade(snd, (i === 0) ? 0 : (r - prevR) * 0.75, (i + 1 === dynoLoops.length) ? 0 : (nextR - r) * 0.75);
    }
    addCurvePoints(rpmTrack.mixerGroup, "volume", pLoad, [[-1.0, -5.5], [0.0, -2.5], [1.0, 2.0]]);
    addCurvePoints(rpmTrack.mixerGroup, "volume", pIsAI, [[0.0, 0.0], [1.0, -7.5]]);

    if (cfg.charAsset) {
        var ct = ev.addGroupTrack("Character_Layer");
        var cs = ct.addSound(pRPM.proxy, "SingleSound", 0.0, 15000.0);
        cs.audioFile = cfg.charAsset;
        cs.looping = true;
        cs.volume = cfg.charVol;
        addCurvePoints(ct.mixerGroup, "volume", pRPM, [[800, -24.0], [cfg.charPeakRpm * 0.55, -8.0], [cfg.charPeakRpm, 0.0]]);
        addCurvePoints(ct.mixerGroup, "volume", pLoad, [[-1.0, -14.0], [0.0, -6.0], [1.0, 0.0]]);
        addCurvePoints(ct.mixerGroup, "volume", pIsAI, [[0.0, 0.0], [1.0, -12.0]]);
    }

    // Gearbox whine
    var gbTrack = ev.addGroupTrack("Gearbox_Whine");
    var gbSnd = gbTrack.addSound(pGearboxKmh.proxy, "SingleSound", 12.0, 368.0);
    gbSnd.audioFile = aGearboxWhine;
    gbSnd.looping = true;
    gbSnd.volume = -13.0;
    addCurvePoints(gbTrack.mixerGroup, "volume", pGearboxKmh, [[0, -60.0], [50, -18.0], [260, -8.0]]);
    addCurvePoints(gbTrack.mixerGroup, "volume", pIsAI, [[0.0, 0.0], [1.0, -20.0]]);

    // Tire scrub
    var tTrack = ev.addGroupTrack("Tire_Scrub");
    var tSnd = tTrack.addSound(pTireSlip.proxy, "SingleSound", 0.08, 0.92);
    tSnd.audioFile = aTireScrub;
    tSnd.looping = true;
    tSnd.volume = -6.0;
    addCurvePoints(tTrack.mixerGroup, "volume", pTireSlip, [[0.0, -80.0], [0.18, -14.0], [0.65, -3.0], [1.0, 0.0]]);

    // Wind, Kerb, Wet, Gravel
    var foleySpecs = [
        { name: "Wind_Rush",   p: pGearboxKmh, min: 45,   len: 335, asset: aWindRush,     pts: [[0,-80],[70,-24],[280,-6]] },
        { name: "Kerb_Rumble", p: pKerb,       min: 0.05, len: 0.95, asset: aKerbRumble,  pts: [[0,-80],[0.2,-12],[1.0,-2]] },
        { name: "Wet_Spray",   p: pWetSpray,   min: 0.05, len: 0.95, asset: aWetSpray,    pts: [[0,-80],[0.25,-16],[1.0,-5]] },
        { name: "Gravel",      p: pGravel,     min: 0.05, len: 0.95, asset: aGravelRattle,pts: [[0,-80],[0.2,-14],[1.0,-3]] }
    ];
    for (var fi = 0; fi < foleySpecs.length; fi++) {
        var fs = foleySpecs[fi];
        var ft = ev.addGroupTrack(fs.name);
        var fsnd = ft.addSound(fs.p.proxy, "SingleSound", fs.min, fs.len);
        fsnd.audioFile = fs.asset;
        fsnd.looping = true;
        addCurvePoints(ft.mixerGroup, "volume", fs.p, fs.pts);
        addCurvePoints(ft.mixerGroup, "volume", pIsAI, [[0.0, 0.0], [1.0, -24.0]]);
    }

    // Cockpit low-pass filter on master track
    var lpf = ev.masterTrack.mixerGroup.effectChain.addEffect("MultibandEqEffect");
    lpf.filterTypeA = 0;
    addCurvePoints(lpf, "frequencyA", pOcclusion, [[0.0, 22000.0], [1.0, 2400.0]]);
}

buildCarEvent({ name: "BMW_M4_GT3_S58",        rpmScale: 1.18, baseVol: 1.5, pitchShift: -1.5, charAsset: null,         charVol: 0,    charPeakRpm: 7500 });
buildCarEvent({ name: "Apex_F1_26_V6Hybrid",   rpmScale: 1.92, baseVol: 1.0, pitchShift:  4.5, charAsset: aF1Turbine,   charVol: -4.0, charPeakRpm: 12200 });
buildCarEvent({ name: "Porsche_911_GT3RS_Flat6", rpmScale: 1.34, baseVol: 1.5, pitchShift: 1.5, charAsset: aPorscheItb,  charVol: -3.5, charPeakRpm: 8800 });

var popEv = studio.project.workspace.addEvent("SFX_ExhaustPop", true);
popEv.folder = vehiclesFolder;
popEv.relationships.banks.add(masterBank);
var popTrack = popEv.addGroupTrack("Pop");
var popSnd = popTrack.addSound(popEv.timeline, "SingleSound", 0.0, 0.28);
popSnd.audioFile = aExhaustPop;
popSnd.volume = 2.5;

studio.project.save();
console.log("=== [RESTORE FMOD] SAVED PROJECT CLEANLY ===");
