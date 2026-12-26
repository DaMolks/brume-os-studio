param([long]$handle,[string]$action)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[Windows.Automation.AutomationElement]::FromHandle([intptr]$handle)
$items=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
if($action.StartsWith('+')) {
 $check=$items | ? { $_.Current.Name -eq $action.Substring(1) } |select -First 1
 $check.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Toggle();exit
}
if($action -eq 'list') { $items | % {if($_.Current.ControlType.ProgrammaticName -match 'Button|Edit'){ $_.Current.Name }};exit }
if($action.StartsWith('=')) {
 $edits=@($items|? {$_.Current.ControlType.ProgrammaticName -eq 'ControlType.Edit'})
 $edits[[int]::Parse($action.Substring(1,1))].GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).SetValue($action.Substring(2));exit
}
$item=$items | ? { $_.Current.Name -eq $action -and $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Button' } |select -First 1
if(!$item){throw "Absent: $action"}
$item.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
