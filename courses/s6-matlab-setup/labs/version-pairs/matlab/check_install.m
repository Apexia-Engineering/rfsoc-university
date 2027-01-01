% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% What is installed, what is licensed, and whether the two agree.
%   >> check_install
% Written from MathWorks documentation and not yet run: this lab's MATLAB
% steps are marked "tool check pending" in the lesson.

fprintf('MATLAB R%s on %s\n\n', version('-release'), computer);

% Product name as `ver` prints it, then the names the license manager may use for it. Lists on
% MathWorks' forum differ, so each spelling is tried. A name that does not exist just tests as 0.
products = {
    'MATLAB Coder',              {'MATLAB_Coder'}
    'Fixed-Point Designer',      {'Fixed_Point_Toolbox', 'Fixed_Point_Designer'}
    'Signal Processing Toolbox', {'Signal_Toolbox', 'Signal_Processing_Toolbox'}
    'DSP System Toolbox',        {'Signal_Blocks', 'DSP_System_Toolbox'}
    'Simulink',                  {'SIMULINK'}
    'HDL Coder',                 {'Simulink_HDL_Coder', 'HDL_Coder'}
    'DSP HDL Toolbox',           {'DSP_HDL_Toolbox'}
    'SoC Blockset',              {'SoC_Blockset'}
    };

installed = ver;
names = {installed.Name};
fprintf('%-28s%-12s%-12s\n', 'Product', 'installed', 'licensed');
for k = 1:size(products, 1)
    isHere = any(strcmp(names, products{k, 1}));
    hasKey = any(cellfun(@(f) license('test', f) == 1, products{k, 2}));   % it may still be in use
    fprintf('%-28s%-12s%-12s\n', products{k, 1}, yesno(isHere), yesno(hasKey));
end

fprintf('\nInstalled is about files. Licensed is about permission. You need both,\n');
fprintf('and only a real run proves it: next, run the FIR smoke test.\n');

function s = yesno(t)
if t, s = 'yes'; else, s = 'no'; end
end
