{ Export the connected component pads on the active PCB, without editing the board.
  TStringList encoding varies by Designer version. Restrict the CSV to ASCII. }

function PinField(Value);
var I, C;
begin
    if (Value = '') or (Trim(Value) <> Value) then Raise('Empty or padded pin field.');
    for I := 1 to Length(Value) do
    begin
        C := Ord(Value[I]);
        if (C < 32) or (C > 126) or (C = 34) then
            Raise('Use an independent UTF-8 CSV for non-ASCII or quoted fields.');
    end;
    Result := '"' + Value + '"';
end;

procedure ExportPcbPins;
var Board, It, Pad, Lines, Picker, Omitted;
begin
    Board := PCBServer.GetCurrentPCBBoard;
    if Board = nil then Raise('Open the saved PCB to inspect.');
    if CompareText(ExtractFileExt(Board.FileName), '.PcbDoc') <> 0 then
        Raise('Activate a saved .PcbDoc.');
    Lines := TStringList.Create;
    try
        Lines.Add('Net,Designator,Pin');
        Omitted := 0;
        It := Board.BoardIterator_Create;
        try
            It.AddFilter_ObjectSet(MkSet(ePadObject));
            It.AddFilter_LayerSet(AllLayers);
            It.AddFilter_Method(eProcessAll);
            Pad := It.FirstPCBObject;
            while Pad <> nil do
            begin
                if Pad.InComponent and (Pad.Net <> nil) then
                    Lines.Add(PinField(Pad.Net.Name) + ',' + PinField(Pad.Component.Name.Text) +
                              ',' + PinField(Pad.Name))
                else
                    Omitted := Omitted + 1;
                Pad := It.NextPCBObject;
            end;
        finally
            Board.BoardIterator_Destroy(It);
        end;
        if Lines.Count < 2 then Raise('No connected component pads.');
        Picker := TSaveDialog.Create(nil);
        try
            Picker.Title := 'Save connected pads for ' + ExtractFileName(Board.FileName);
            Picker.Filter := 'CSV files|*.csv';
            Picker.FileName := ChangeFileExt(ExtractFileName(Board.FileName), '.pins.csv');
            if not Picker.Execute then Exit;
            if CompareText(ExtractFileExt(Picker.FileName), '.csv') <> 0 then Raise('Choose a CSV file.');
            if FileExists(Picker.FileName) then Raise('Choose a fresh destination.');
            Lines.SaveToFile(Picker.FileName);
            ShowMessage(IntToStr(Lines.Count - 1) + ' connected component pads exported. Review ' +
                        IntToStr(Omitted) + ' unassigned or free pads in Designer.');
        finally
            Picker.Free;
        end;
    finally
        Lines.Free;
    end;
end;
