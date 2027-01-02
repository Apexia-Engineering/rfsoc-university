% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% An IP core with AXI4-Stream in and out, for any Xilinx part: HDL Coder's IP Core Generation
% workflow with the Generic Xilinx Platform. Build the model fir_stream.slx first, by the steps in
% the lesson: an atomic subsystem DUT with ports x_data, x_valid, y_data and y_valid.
%
% Vivado packs the core at the end, so tell MATLAB where one is, once per session:
%   hdlsetuptoolpath('ToolName', 'Xilinx Vivado', 'ToolPath', '<path to the vivado program>');
%
% Written from MathWorks documentation and not yet run: see the lesson's stamp. The platform, device,
% IP core and interface settings are spelled as in two models that HDL Coder saved
% (strath-sdr/rfsoc_ofdm).

mdl = 'fir_stream';
dut = [mdl '/DUT'];
load_system(mdl);

% What to generate, and for which part
hdlset_param(mdl, 'HDLSubsystem', dut);
hdlset_param(mdl, 'TargetLanguage', 'Verilog');
hdlset_param(mdl, 'Workflow', 'IP Core Generation');
hdlset_param(mdl, 'TargetPlatform', 'Generic Xilinx Platform');
hdlset_param(mdl, 'SynthesisTool', 'Xilinx Vivado');
hdlset_param(mdl, 'SynthesisToolChipFamily', 'Zynq UltraScale+ RFSoC');
hdlset_param(mdl, 'SynthesisToolDeviceName', 'xczu48dr-ffvg1517-2-e');   % RFSoC 4x2; the packing project uses it
hdlset_param(mdl, 'ResourceReport', 'on');
hdlset_param(mdl, 'Traceability', 'on');
hdlset_param(mdl, 'GenerateValidationModel', 'on');
hdlset_param(dut, 'IPCoreName', 'fir_stream');
hdlset_param(dut, 'IPCoreVersion', '1.0');

% Which port goes to which interface
map = {'x_data',  'AXI4-Stream Slave',  'Data'
       'x_valid', 'AXI4-Stream Slave',  'Valid'
       'y_data',  'AXI4-Stream Master', 'Data'
       'y_valid', 'AXI4-Stream Master', 'Valid'};
for k = 1:size(map, 1)
    port = [dut '/' map{k, 1}];
    hdlset_param(port, 'IOInterface', map{k, 2});
    hdlset_param(port, 'IOInterfaceMapping', map{k, 3});
end

% Generate and pack the core, and stop there. You place it in your own Vivado design later.
hWC = hdlcoder.WorkflowConfig('SynthesisTool', 'Xilinx Vivado', 'TargetWorkflow', 'IP Core Generation');
hWC.ProjectFolder = 'hdl_prj';
hWC.AllowUnsupportedToolVersion = false;             % true: accept a Vivado newer than the tested one
hWC.RunTaskGenerateRTLCodeAndIPCore = true;
hWC.GenerateIPCoreReport = true;
hWC.RunTaskCreateProject = false;
hWC.RunTaskGenerateSoftwareInterface = false;
hWC.RunTaskBuildFPGABitstream = false;
hWC.RunTaskProgramTargetDevice = false;
validate(hWC);
hdlcoder.runWorkflow(dut, hWC);
