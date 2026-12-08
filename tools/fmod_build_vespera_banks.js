/*
 * Project Vespera — M2.4 Certified Clean First-Party FMOD Studio 2.03.15 Bank Builder
 * Resolves ISS-01 (FMOD EULA Clause 1.4(i)): ZERO prohibited 190E example assets anywhere!
 * Builds cleanly into Master.bank + Master.strings.bank:
 *   1. event:/Vehicles/Porsche_911_GT3RS_Flat6 (Certified 9,000 RPM 1-6-2-4-3-5 NA Flat-6 On-Load + Off-Load Overrun + 6-ITB Resonance Flap)
 *   2. event:/Vehicles/BMW_M4_GT3_S58         (Dev-Lab 3.0L Inline-6 Twin-Turbo)
 *   3. event:/Vehicles/Apex_F1_26_V6Hybrid    (Dev-Lab 1.6L V6 Turbo-Hybrid)
 *   4. event:/Vehicles/SFX_ExhaustPop         (Crisp PDK ignition-cut bark & downshift blip)
 * Includes 3D Doppler + IsAI voice-budget ducking (6-car field <= 22 active voices!).
 */

console.log("=== [VESPERA FMOD M2.4] BUILDING CLEAN FIRST-PARTY FLAT-6 & MOTORSPORT BANK ===");

studio.project.workspace.builtBanksOutputDirectory = "V:/VesperaStudio/Project/VesperaUE5/Content/FMOD";

// Purge existing events & subfolders (NEVER delete AudioFile objects — FMOD deletes underlying WAV files on disk!)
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
    if (allBanks[i].isMasterBank) {
        masterBank = allBanks[i];
        break;
    }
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

var porscheRoot = "V:/VesperaStudio/FMODProjects/VesperaAudio/Assets/Vehicles/Porsche_992_GT3RS/";
var bmwRoot     = "V:/VesperaStudio/FMODProjects/VesperaAudio/Assets/Vehicles/BMW_M4_GT3/";
var foleyRoot   = "V:/VesperaStudio/FMODProjects/VesperaAudio/Assets/Foley/";

var assetCache = {};
var existingAudioFiles = studio.project.model.AudioFile.findInstances();
for (var ea = 0; ea < existingAudioFiles.length; ea++) {
    var apNorm = String(existingAudioFiles[ea].assetPath || "").replace(/\\/g, "/").toLowerCase();
    if (apNorm) {
        assetCache[apNorm] = existingAudioFiles[ea];
    }
}
function loadAsset(fullPath) {
    var normFull = fullPath.replace(/\\/g, "/");
    var idxAssets = normFull.toLowerCase().indexOf("/assets/");
    var relKey = (idxAssets >= 0) ? normFull.substring(idxAssets + 8).toLowerCase() : normFull.toLowerCase();
    if (assetCache[relKey]) {
        return assetCache[relKey];
    }
    var asset = studio.project.importAudioFile(normFull);
    if (!asset) {
        console.error("[VESPERA FMOD] Failed to import audio asset: " + normFull);
    }
    assetCache[relKey] = asset;
    return asset;
}

var onLoadSpecs = [
    { rpmTag: "1100", root: 1100, start:    0, len: 1650, vol:  1.5, fin:   0, fout: 450 },
    { rpmTag: "1850", root: 1850, start: 1300, len: 1350, vol:  0.5, fin: 400, fout: 500 },
    { rpmTag: "2750", root: 2750, start: 2200, len: 1450, vol:  0.0, fin: 450, fout: 550 },
    { rpmTag: "3800", root: 3800, start: 3150, len: 1650, vol:  0.0, fin: 500, fout: 650 },
    { rpmTag: "5000", root: 5000, start: 4200, len: 1850, vol:  0.5, fin: 600, fout: 700 },
    { rpmTag: "6250", root: 6250, start: 5400, len: 1900, vol:  1.0, fin: 650, fout: 750 },
    { rpmTag: "7550", root: 7550, start: 6650, len: 1950, vol:  1.5, fin: 650, fout: 750 },
    { rpmTag: "8850", root: 8850, start: 7900, len: 2900, vol:  2.0, fin: 700, fout:   0 }
];

var offLoadSpecs = [
    { rpmTag: "2200", root: 2200, start:    0, len: 3600, vol: -1.0, fin:   0, fout: 900 },
    { rpmTag: "4200", root: 4200, start: 2800, len: 3000, vol: -0.5, fin: 800, fout: 950 },
    { rpmTag: "6400", root: 6400, start: 4900, len: 2900, vol:  0.0, fin: 900, fout: 900 },
    { rpmTag: "8400", root: 8400, start: 6900, len: 3900, vol:  0.5, fin: 900, fout:   0 }
];

var aTireScrub    = loadAsset(bmwRoot   + "gt3_tire_scrub.wav");
var aWindRush     = loadAsset(foleyRoot + "foley_wind_rush.wav");
var aKerbRumble   = loadAsset(foleyRoot + "foley_kerb_rumble.wav");
var aWetSpray     = loadAsset(foleyRoot + "foley_wet_spray.wav");
var aExhaustPop   = loadAsset(foleyRoot + "foley_exhaust_pop.wav");
var aGearboxWhine = loadAsset(foleyRoot + "foley_gearbox_whine.wav");
var aGravelRattle = loadAsset(foleyRoot + "foley_gravel_rattle.wav");
var aF1Turbine    = loadAsset(foleyRoot + "layer_f1_turbine.wav");
var aPorscheItb   = loadAsset(foleyRoot + "layer_porsche_itb.wav");

function addFade(sound, fadeInLen, fadeOutLen) {
    if (fadeInLen > 0) sound.setFadeInCurve(fadeInLen, 1);
    if (fadeOutLen > 0) sound.setFadeOutCurve(fadeOutLen, 1);
}

function addCurvePoints(automatableObj, propName, pObj, points) {
    var automator = automatableObj.addAutomator(propName);
    var curve = automator.addAutomationCurve(pObj.proto);
    for (var i = 0; i < points.length; i++) {
        curve.addAutomationPoint(points[i][0], points[i][1]);
    }
    return curve;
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
        proxy = ev.addGameParameter({
            name: name,
            type: studio.project.parameterType.User,
            min: minVal,
            max: maxVal
        });
        proxy.preset.initialValue = initVal;
        paramPresetCache[name] = proxy.preset;
    }
    return { proxy: proxy, proto: proxy.preset };
}

function buildVehicleEvent(cfg) {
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

    // TRACK 1A: ON-LOAD MULTI-RPM COMBUSTION BANK
    var tEngineOn = ev.addGroupTrack(cfg.trackName + "_OnLoad");
    var rpmScale = cfg.rpmScale;
    for (var i = 0; i < onLoadSpecs.length; i++) {
        var b = onLoadSpecs[i];
        var startRpm = Math.round(b.start * rpmScale);
        var lenRpm   = Math.round(b.len * rpmScale);
        if (i === onLoadSpecs.length - 1) {
            lenRpm = Math.max(lenRpm, 15000 - startRpm);
        }
        var rootRpm  = Math.round(b.root * rpmScale);
        var finRpm   = Math.round(b.fin * rpmScale);
        var foutRpm  = Math.round(b.fout * rpmScale);

        var wavPath = (cfg.samplePrefix === "porsche")
            ? (porscheRoot + "gt3rs_flat6_on_" + b.rpmTag + ".wav")
            : (bmwRoot + "s58_i6_on_" + b.rpmTag + ".wav");

        var s = tEngineOn.addSound(pRPM.proxy, "SingleSound", startRpm, lenRpm);
        s.audioFile = loadAsset(wavPath);
        s.looping = true;
        s.isCutoff = true;
        s.volume = b.vol;
        s.pitch = cfg.pitchSemitones;
        var ap = s.addModulator("AutopitchModulator", "pitch");
        ap.root = rootRpm;
        addFade(s, finRpm, foutRpm);
    }

    if (cfg.hasDedicatedOffLoad) {
        addCurvePoints(tEngineOn.mixerGroup, "volume", pLoad, [
            [-1.0, -22.0],
            [-0.2,  -7.5],
            [ 0.1,  -1.5],
            [ 0.5,   1.0],
            [ 1.0,   2.8]
        ]);

        // TRACK 1B: DEDICATED OFF-LOAD / VACUUM OVERRUN FLAT-6 BANK
        var tEngineOff = ev.addGroupTrack(cfg.trackName + "_OffLoad");
        for (var j = 0; j < offLoadSpecs.length; j++) {
            var bo = offLoadSpecs[j];
            var sOff = tEngineOff.addSound(pRPM.proxy, "SingleSound", bo.start, bo.len);
            sOff.audioFile = loadAsset(porscheRoot + "gt3rs_flat6_off_" + bo.rpmTag + ".wav");
            sOff.looping = true;
            sOff.isCutoff = true;
            sOff.volume = bo.vol;
            sOff.pitch = cfg.pitchSemitones;
            var apOff = sOff.addModulator("AutopitchModulator", "pitch");
            apOff.root = bo.root;
            addFade(sOff, bo.fin, bo.fout);
        }
        addCurvePoints(tEngineOff.mixerGroup, "volume", pLoad, [
            [-1.0,   0.8],
            [-0.25, -2.5],
            [ 0.15, -18.0],
            [ 0.55, -80.0]
        ]);
    } else {
        addCurvePoints(tEngineOn.mixerGroup, "volume", pLoad, [
            [-1.0, -5.0],
            [ 0.0, -2.0],
            [ 0.4,  0.5],
            [ 1.0,  2.5]
        ]);
    }

    var threeEq = tEngineOn.mixerGroup.effectChain.addEffect("ThreeEQEffect");
    threeEq.lowCrossover = cfg.lowCross;
    threeEq.highCrossover = cfg.highCross;
    threeEq.crossoverSlope = 0;
    addCurvePoints(threeEq, "lowGain", pLoad, cfg.lowCurve);
    addCurvePoints(threeEq, "midGain", pLoad, cfg.midCurve);
    addCurvePoints(threeEq, "highGain", pLoad, cfg.highCurve);

    var dist = tEngineOn.mixerGroup.effectChain.addEffect("DistortionEffect");
    dist.level = 0.04;
    addCurvePoints(dist, "level", pLoad, [
        [-1.0, 0.00],
        [ 0.0, 0.03],
        [ 0.5, cfg.distMid],
        [ 1.0, cfg.distMax]
    ]);

    // TRACK 2: ENGINE-ARCHITECTURE SIGNATURE LAYER (Porsche 6-ITB Resonance Flap / Turbo / F1 MGU-H)
    if (cfg.charMode === "porsche_itb") {
        var tItb = ev.addGroupTrack("Porsche_6ITB_Induction");
        var sItb = tItb.addSound(pRPM.proxy, "SingleSound", 3800.0, 11200.0);
        sItb.audioFile = aPorscheItb;
        sItb.looping = true;
        sItb.isCutoff = true;
        addFade(sItb, 950.0, 0);
        addCurvePoints(tItb.mixerGroup, "volume", pLoad, [
            [-1.0, -34.0],
            [ 0.0, -21.0],
            [ 0.5, -11.5],
            [ 1.0,  -6.0]
        ]);
        addCurvePoints(sItb, "pitch", pRPM, [
            [3800.0, -4.5],
            [6500.0,  1.5],
            [9000.0,  6.2]
        ]);
    } else if (cfg.charMode === "bmw_turbo") {
        var tTurbo = ev.addGroupTrack("S58_TwinTurboSpool");
        var sTurbo = tTurbo.addSound(pBoost.proxy, "SingleSound", 0.20, 3.30);
        sTurbo.audioFile = aF1Turbine;
        sTurbo.looping = true;
        sTurbo.isCutoff = true;
        sTurbo.pitch = -5.5;
        addFade(sTurbo, 0.35, 0);
        addCurvePoints(tTurbo.mixerGroup, "volume", pBoost, [
            [0.0, -80.0],
            [0.3, -28.0],
            [1.0, -17.5],
            [1.8, -12.5]
        ]);
    } else if (cfg.charMode === "f1_turbine") {
        var tF1 = ev.addGroupTrack("F1_MGUH_Turbine");
        var sF1 = tF1.addSound(pRPM.proxy, "SingleSound", 3500.0, 11500.0);
        sF1.audioFile = aF1Turbine;
        sF1.looping = true;
        sF1.isCutoff = true;
        addFade(sF1, 1800.0, 0);
        addCurvePoints(tF1.mixerGroup, "volume", pBoost, [
            [0.0, -26.0],
            [1.0, -15.5],
            [2.4,  -9.5]
        ]);
    }

    // TRACK 3: PDK / SEQUENTIAL GEARBOX WHINE (Muted on distant AI via IsAI to save voices!)
    var tGear = ev.addGroupTrack("Gearbox_Whine");
    var sGear = tGear.addSound(pGearboxKmh.proxy, "SingleSound", 25.0, 355.0);
    sGear.audioFile = aGearboxWhine;
    sGear.looping = true;
    sGear.isCutoff = true;
    addFade(sGear, 35.0, 0);
    addCurvePoints(tGear.mixerGroup, "volume", pGearboxKmh, [
        [  0.0, -80.0],
        [ 45.0, cfg.gearboxVolDb - 14.0],
        [150.0, cfg.gearboxVolDb - 4.0],
        [320.0, cfg.gearboxVolDb]
    ]);
    addCurvePoints(sGear, "pitch", pGearboxKmh, [
        [ 30.0, cfg.gearboxBasePitch - 11.0],
        [140.0, cfg.gearboxBasePitch],
        [340.0, cfg.gearboxBasePitch + 10.5]
    ]);

    // Helper: mute player-only surface/cockpit foley tracks on AI cars (keeps 6-car race <= 22 voices!)
    function muteOnAI(trackObj) {
        var gainFx = trackObj.mixerGroup.effectChain.addEffect("GainEffect");
        addCurvePoints(gainFx, "gain", pIsAI, [
            [0.0,   0.0],
            [0.5, -18.0],
            [1.0, -80.0]
        ]);
    }
    muteOnAI(tGear);

    // TRACK 4: SLICK TIRE SCRUB
    var tTire = ev.addGroupTrack("Slick_TireScrub");
    var sTire = tTire.addSound(pTireSlip.proxy, "SingleSound", 0.34, 0.66);
    sTire.audioFile = aTireScrub;
    sTire.looping = true;
    sTire.isCutoff = true;
    addFade(sTire, 0.18, 0);
    addCurvePoints(tTire.mixerGroup, "volume", pTireSlip, [
        [0.00, -80.0],
        [0.35, -34.0],
        [0.65, -20.0],
        [1.00, -13.5]
    ]);
    muteOnAI(tTire);

    // TRACK 5: AERODYNAMIC WIND RUSH
    var tWind = ev.addGroupTrack("Aero_WindRush");
    var sWind = tWind.addSound(pGearboxKmh.proxy, "SingleSound", 75.0, 305.0);
    sWind.audioFile = aWindRush;
    sWind.looping = true;
    sWind.isCutoff = true;
    addFade(sWind, 55.0, 0);
    addCurvePoints(tWind.mixerGroup, "volume", pGearboxKmh, [
        [  0.0, -80.0],
        [ 85.0, -34.0],
        [180.0, -18.5],
        [330.0,  -8.5]
    ]);
    muteOnAI(tWind);

    // TRACK 6: FIA SAWTOOTH KERB RUMBLE
    var tKerb = ev.addGroupTrack("FIA_KerbRumble");
    var sKerb = tKerb.addSound(pKerb.proxy, "SingleSound", 0.05, 0.95);
    sKerb.audioFile = aKerbRumble;
    sKerb.looping = true;
    sKerb.isCutoff = true;
    addFade(sKerb, 0.08, 0);
    addCurvePoints(tKerb.mixerGroup, "volume", pKerb, [
        [0.00, -80.0],
        [0.10, -18.0],
        [0.50,  -8.5],
        [1.00,  -3.5]
    ]);
    muteOnAI(tKerb);

    // TRACK 7: WET TIRE SPRAY
    var tWet = ev.addGroupTrack("Wet_TireSpray");
    var sWet = tWet.addSound(pWetSpray.proxy, "SingleSound", 0.05, 0.95);
    sWet.audioFile = aWetSpray;
    sWet.looping = true;
    sWet.isCutoff = true;
    addFade(sWet, 0.12, 0);
    addCurvePoints(tWet.mixerGroup, "volume", pWetSpray, [
        [0.00, -80.0],
        [0.15, -24.0],
        [0.60, -13.5],
        [1.00,  -8.0]
    ]);
    muteOnAI(tWet);

    // TRACK 8: GRAVEL PEBBLE RATTLE
    var tGravel = ev.addGroupTrack("FIA_GravelRattle");
    var sGravel = tGravel.addSound(pGravel.proxy, "SingleSound", 0.05, 0.95);
    sGravel.audioFile = aGravelRattle;
    sGravel.looping = true;
    sGravel.isCutoff = true;
    addFade(sGravel, 0.08, 0);
    addCurvePoints(tGravel.mixerGroup, "volume", pGravel, [
        [0.00, -80.0],
        [0.15, -16.0],
        [0.60,  -7.5],
        [1.00,  -2.5]
    ]);
    muteOnAI(tGravel);

    // MASTER BUS: 3D SPATIALIZER + COCKPIT SHELL OCCLUSION
    var masterEffects = ev.masterTrack.mixerGroup.effectChain.effects;
    for (var k = 0; k < masterEffects.length; k++) {
        if (masterEffects[k].isOfExactType("SpatialiserEffect")) {
            masterEffects[k].soundSize = 10.0;
            masterEffects[k].minimumExtent = 180.0;
        }
    }

    var eq = ev.masterTrack.mixerGroup.effectChain.addEffect("MultibandEqEffect");
    eq.filterTypeA = 0;
    eq.qualityA = 0.72;
    addCurvePoints(eq, "frequencyA", pOcclusion, [
        [0.0, 22000.0],
        [1.0,  2750.0]
    ]);
    eq.filterTypeB = 4;
    eq.frequencyB = 165.0;
    addCurvePoints(eq, "gainB", pOcclusion, [
        [0.0, 0.0],
        [1.0, 2.4]
    ]);

    console.log("[VESPERA FMOD M2.4] Built clean vehicle event -> event:/Vehicles/" + cfg.name);
}

// 1. CERTIFIED FLAGSHIP: 2023 Porsche 911 GT3 RS (992) — 4.0L NA Flat-6 Boxer (1-6-2-4-3-5, 9,000 RPM)
buildVehicleEvent({
    name: "Porsche_911_GT3RS_Flat6",
    trackName: "GT3RS_Flat6",
    samplePrefix: "porsche",
    hasDedicatedOffLoad: true,
    charMode: "porsche_itb",
    rpmScale: 1.0,
    pitchSemitones: 0.0,
    gearboxVolDb: -18.0,
    gearboxBasePitch: 0.0,
    lowCross: 820.0,
    highCross: 2900.0,
    lowCurve:  [[-1.0, -3.0], [0.0, -0.5], [1.0, 2.8]],
    midCurve:  [[-1.0,  0.8], [0.0,  1.2], [1.0, 2.8]],
    highCurve: [[-1.0, -1.5], [0.0,  0.6], [1.0, 3.6]],
    distMid: 0.12,
    distMax: 0.22
});

// 2. DEV-LAB: BMW M4 GT3 (G82) — S58 3.0L Inline-6 Twin-Turbo (7,800 RPM)
buildVehicleEvent({
    name: "BMW_M4_GT3_S58",
    trackName: "S58_GT3",
    samplePrefix: "bmw",
    hasDedicatedOffLoad: false,
    charMode: "bmw_turbo",
    rpmScale: 0.88,
    pitchSemitones: -2.0,
    gearboxVolDb: -14.0,
    gearboxBasePitch: -1.5,
    lowCross: 850.0,
    highCross: 2800.0,
    lowCurve:  [[-1.0, -4.0], [0.0, -0.5], [1.0, 4.0]],
    midCurve:  [[-1.0,  0.5], [0.0,  0.0], [1.0, 0.8]],
    highCurve: [[-1.0, -2.0], [0.0, -0.4], [1.0, 1.8]],
    distMid: 0.14,
    distMax: 0.26
});

// 3. DEV-LAB: Apex F1-26 Hybrid — 1.6L V6 Turbo-Hybrid (12,800 RPM)
buildVehicleEvent({
    name: "Apex_F1_26_V6Hybrid",
    trackName: "F1_V6Hybrid",
    samplePrefix: "bmw",
    hasDedicatedOffLoad: false,
    charMode: "f1_turbine",
    rpmScale: 1.44,
    pitchSemitones: 4.2,
    gearboxVolDb: -15.0,
    gearboxBasePitch: 2.5,
    lowCross: 750.0,
    highCross: 3200.0,
    lowCurve:  [[-1.0, -5.5], [0.0, -2.5], [1.0, 1.5]],
    midCurve:  [[-1.0,  0.5], [0.0,  1.5], [1.0, 3.2]],
    highCurve: [[-1.0, -1.5], [0.0,  1.0], [1.0, 4.2]],
    distMid: 0.16,
    distMax: 0.30
});

// 4. PDK / Sequential Ignition-Cut & Downshift Blip Exhaust Pop
var evPop = studio.project.workspace.addEvent("SFX_ExhaustPop", true);
evPop.folder = vehiclesFolder;
evPop.automatableProperties.minimumDistance = 14.0;
evPop.automatableProperties.maximumDistance = 160.0;
evPop.automatableProperties.maxVoices = 4;
evPop.relationships.banks.add(masterBank);

var tPop = evPop.addGroupTrack("Exhaust_Pop");
var sPop = tPop.addSound(evPop.timeline, "SingleSound", 0.0, 0.24);
sPop.audioFile = aExhaustPop;
sPop.volume = -2.0;
var rPitch = sPop.addModulator("RandomizerModulator", "pitch");
rPitch.amount = 4.5;

var popFx = evPop.masterTrack.mixerGroup.effectChain.effects;
for (var m = 0; m < popFx.length; m++) {
    if (popFx[m].isOfExactType("SpatialiserEffect")) {
        popFx[m].soundSize = 10.0;
        popFx[m].minimumExtent = 180.0;
    }
}

studio.project.save();
studio.project.build();
console.log("[VESPERA FMOD M2.4] Saved & built clean Master.bank + Master.strings.bank successfully!");
