function v21_export(outDir, dataRoot)
%V21_EXPORT  The five domains that change under corpus v2.1 (brake_caliper,
%   wind_turbine, robot_welding, water_process, deltaiot), from an extracted
%   corpus-v2.1 tree DATAROOT: module state + LP/remainder/attribution exports
%   (run_list, for certify.py / zero_width.py / flint_remainder.py) and the
%   xi-instances with owners (sys_export, for the RQ3 plan). Stamped (form H).
    doms = mmscore.io.corpus();
    want = {'brake_caliper', 'wind_turbine', 'robot_welding', 'water_process', 'deltaiot'};
    paths = {}; ids = {}; labels = {};
    for i = 1:numel(doms)
        d = doms(i);
        if ~any(strcmp(d.name, want)), continue; end
        paths{end+1} = fullfile(dataRoot, 'CPS-MMS-dataset', d.json_file); %#ok<AGROW>
        ids{end+1} = d.scenario_id; labels{end+1} = ['v21/' d.name]; %#ok<AGROW>
    end
    if ~isfolder(outDir), mkdir(outDir); end
    run_list(outDir, 'v21', paths, ids, labels);
    sys_export(outDir, 'v21', paths, ids, labels);
end
