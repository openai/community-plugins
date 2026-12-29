{ DelphiScript. Run InspectRoute or ApplyRoute with the staged PCB active.
  The adjacent .route.txt is plain data. Nothing here saves a document. }

procedure RequireRoute(Condition, Explanation);
begin
    if not Condition then Raise(Explanation);
end;

procedure CheckChars(Value, Allowed);
var I;
begin
    RequireRoute((Length(Value) > 0) and (Length(Value) <= 64), 'Invalid route field length.');
    for I := 1 to Length(Value) do
        RequireRoute(Pos(Copy(Value, I, 1), Allowed) > 0, 'Invalid character in route request.');
end;

function LoadRequest(Board, Lines);
var Picker, Name, I, Microns, Value;
begin
    Result := False;
    Name := ExtractFileName(Board.FileName);
    RequireRoute((Length(Name) = 48) and (Copy(Name, 1, 9) = 'PE-Route-') and
                 (Copy(Name, 42, 7) = '.PcbDoc'), 'Activate the staged PE-Route board copy.');
    CheckChars(Copy(Name, 10, 32), '0123456789abcdef');
    Picker := TOpenDialog.Create(nil);
    try
        Picker.Title := 'Select the staged route request beside this board';
        Picker.Filter := 'Route request|*.route.txt';
        if not Picker.Execute then Exit;
        RequireRoute(CompareText(Picker.FileName, ChangeFileExt(Board.FileName, '.route.txt')) = 0,
                     'Request path does not match the active board.');
        Lines.LoadFromFile(Picker.FileName);
    finally
        Picker.Free;
    end;
    RequireRoute(Lines.Count = 9, 'Expected nine route request lines.');
    RequireRoute((Lines.Strings[0] = 'PE-ROUTE-1') and (Lines.Strings[1] = Name),
                 'Wrong request version or board.');
    { Net, first designator and pad, second designator and pad, layer, width in um. }
    for I := 2 to 6 do
    begin
        Value := Lines.Strings[I];
        if (I = 2) and (Copy(Value, 1, 1) = '/') then Value := Copy(Value, 2, Length(Value));
        CheckChars(Value, 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_+-');
    end;
    RequireRoute((Lines.Strings[7] = 'Top Layer') or (Lines.Strings[7] = 'Bottom Layer'),
                 'Expected Top Layer or Bottom Layer.');
    CheckChars(Lines.Strings[8], '0123456789');
    Microns := StrToInt(Lines.Strings[8]);
    RequireRoute((Microns >= 50) and (Microns <= 1000), 'Width must be 50 to 1000 um.');
    Result := True;
end;

function FindPad(Board, NetName, Ref, Number, Layer);
var It, Pad, Found, Count;
begin
    Found := nil;
    Count := 0;
    It := Board.BoardIterator_Create;
    try
        It.AddFilter_ObjectSet(MkSet(ePadObject));
        It.AddFilter_LayerSet(AllLayers);
        It.AddFilter_Method(eProcessAll);
        Pad := It.FirstPCBObject;
        while Pad <> nil do
        begin
            if Pad.Net <> nil then
                if CompareStr(Pad.Net.Name, NetName) = 0 then Count := Count + 1;
            if Pad.InComponent then
                if (CompareStr(Pad.Component.Name.Text, Ref) = 0) and
                   (CompareStr(Pad.Name, Number) = 0) then
                begin
                    RequireRoute(Found = nil, 'Ambiguous pad ' + Ref + '.' + Number);
                    Found := Pad;
                end;
            Pad := It.NextPCBObject;
        end;
    finally
        Board.BoardIterator_Destroy(It);
    end;
    RequireRoute(Count = 2, 'The net must have exactly two pads on the board.');
    RequireRoute(Found <> nil, 'Missing pad ' + Ref + '.' + Number);
    RequireRoute(Found.Net <> nil, 'Pad has no net.');
    RequireRoute(CompareStr(Found.Net.Name, NetName) = 0, 'Pad net mismatch.');
    RequireRoute(Found.Layer = Layer, 'Both pads must be on the requested outer layer.');
    Result := Found;
end;

function JoinsPads(Track, A, B);
begin
    Result := ((Track.X1 = A.X) and (Track.Y1 = A.Y) and (Track.X2 = B.X) and (Track.Y2 = B.Y))
           or ((Track.X1 = B.X) and (Track.Y1 = B.Y) and (Track.X2 = A.X) and (Track.Y2 = A.Y));
end;

{ Return only the two supported states: no route or exactly the requested track.
  The board and net must agree. DRC and schematic comparison remain separate. }
function HasRoute(Board, A, B, Layer, Width);
var It, Obj, Track, NetTrack;
begin
    Track := nil;
    It := Board.BoardIterator_Create;
    try
        It.AddFilter_ObjectSet(MkSet(eTrackObject, eViaObject, eArcObject, eFillObject,
                                    eRegionObject, ePolyObject));
        It.AddFilter_LayerSet(AllLayers);
        It.AddFilter_Method(eProcessAll);
        Obj := It.FirstPCBObject;
        while Obj <> nil do
        begin
            if (Obj.ObjectId = eTrackObject) and (Obj.Layer = Layer) then
                if JoinsPads(Obj, A, B) then
                begin
                    RequireRoute(Obj.Net <> nil, 'An unassigned track already spans the pads.');
                    RequireRoute(Obj.Net.I_ObjectAddress = A.Net.I_ObjectAddress,
                                 'Another net already spans the pads.');
                end;
            if Obj.Net <> nil then
                if Obj.Net.I_ObjectAddress = A.Net.I_ObjectAddress then
                begin
                    RequireRoute((Track = nil) and (Obj.ObjectId = eTrackObject),
                                 'Other copper exists on the requested net.');
                    RequireRoute((Obj.Layer = Layer) and (Obj.Width = Width) and JoinsPads(Obj, A, B),
                                 'Existing track differs from the request.');
                    Track := Obj;
                end;
            Obj := It.NextPCBObject;
        end;
    finally
        Board.BoardIterator_Destroy(It);
    end;
    Result := Track <> nil;
    if Result then
    begin
        RequireRoute(A.Net.GetPrimitiveCount(MkSet(eTrackObject)) = 1, 'Net track count mismatch.');
        NetTrack := A.Net.GetPrimitiveAt(1, eTrackObject);
        RequireRoute(NetTrack <> nil, 'Track missing from the net.');
        RequireRoute(NetTrack.I_ObjectAddress = Track.I_ObjectAddress, 'Net track identity mismatch.');
    end
    else RequireRoute(A.Net.GetPrimitiveCount(MkSet(eTrackObject)) = 0, 'Stale net track list.');
end;

procedure InsertTrack(Board, A, B, Layer, Width);
var Track;
begin
    PCBServer.PreProcess;
    try
        Track := PCBServer.PCBObjectFactory(eTrackObject, eNoDimension, eCreate_Default);
        RequireRoute(Track <> nil, 'Could not create a track.');
        Track.Layer := Layer;
        Track.Width := Width;
        Track.X1 := A.X;
        Track.Y1 := A.Y;
        Track.X2 := B.X;
        Track.Y2 := B.Y;
        Track.Net := A.Net;
        Board.AddPCBObject(Track);
        PCBServer.SendMessageToRobots(Board.I_ObjectAddress, c_Broadcast,
                                      PCBM_BoardRegisteration, Track.I_ObjectAddress);
        { Assigning Track.Net alone can leave the net's own list empty. }
        if A.Net.GetPrimitiveCount(MkSet(eTrackObject)) = 0 then
            A.Net.RegisterWithGroupWarehouse(Track);
        A.Net.ConnectivelyInValidate;
        A.Net.Rebuild;
    finally
        PCBServer.PostProcess;
    end;
    Board.ViewManager_FullUpdate;
end;

function PadSummary(Pad);
begin
    Result := Pad.Component.Name.Text + '.' + Pad.Name + ' at (' +
              FloatToStr(CoordToMMs(Pad.X)) + ', ' + FloatToStr(CoordToMMs(Pad.Y)) + ') mm';
end;

procedure ReviewRoute(DoApply);
var Board, BoardPath, BoardAddress, Lines, Layer, Width, A, B, Summary, Present,
    NetAddress, AX, AY, BX, BY;
begin
    RequireRoute(PCBServer <> nil, 'Open the copied PCB in Altium Designer.');
    Board := PCBServer.GetCurrentPCBBoard;
    RequireRoute(Board <> nil, 'Activate the copied PCB.');
    RequireRoute(not Board.IsLibrary, 'Expected a board document.');
    BoardPath := Board.FileName;
    BoardAddress := Board.I_ObjectAddress;
    Lines := TStringList.Create;
    try
        if not LoadRequest(Board, Lines) then Exit;
        if Lines.Strings[7] = 'Top Layer' then Layer := eTopLayer else Layer := eBottomLayer;
        Width := MMsToCoord(StrToInt(Lines.Strings[8]) / 1000.0);
        A := FindPad(Board, Lines.Strings[2], Lines.Strings[3], Lines.Strings[4], Layer);
        B := FindPad(Board, Lines.Strings[2], Lines.Strings[5], Lines.Strings[6], Layer);
        RequireRoute(A.Net.I_ObjectAddress = B.Net.I_ObjectAddress, 'The pads have different net objects.');
        RequireRoute((A.X <> B.X) or (A.Y <> B.Y), 'Expected two distinct pad centers.');
        Present := HasRoute(Board, A, B, Layer, Width);
        Summary := Board.FileName + #13#10 + Lines.Strings[2] + ', ' + Lines.Strings[7] + ', ' +
                   Lines.Strings[8] + ' um' + #13#10 + PadSummary(A) + #13#10 + PadSummary(B) + #13#10;
        if Present then
        begin
            ShowMessage(Summary + 'One matching track found. No change. Verify connectivity and DRC.');
            Exit;
        end;
        if not DoApply then
        begin
            ShowMessage(Summary + 'No track found. Verify the open connection and clear path before ApplyRoute.');
            Exit;
        end;
        { Remember values, not live pad references, across the confirmation dialog. }
        NetAddress := A.Net.I_ObjectAddress;
        AX := A.X;
        AY := A.Y;
        BX := B.X;
        BY := B.Y;
        if MessageDlg(Summary + 'Add one straight track to this copy? Clearance is unchecked. Nothing will be saved.',
                      mtConfirmation, MkSet(mbYes, mbNo), 0) <> mrYes then Exit;
        Board := PCBServer.GetCurrentPCBBoard;
        RequireRoute(Board <> nil, 'Board closed.');
        RequireRoute(Board.I_ObjectAddress = BoardAddress, 'Active board changed.');
        RequireRoute(CompareStr(Board.FileName, BoardPath) = 0, 'Board path changed.');
        A := FindPad(Board, Lines.Strings[2], Lines.Strings[3], Lines.Strings[4], Layer);
        B := FindPad(Board, Lines.Strings[2], Lines.Strings[5], Lines.Strings[6], Layer);
        RequireRoute((A.Net.I_ObjectAddress = NetAddress) and (B.Net.I_ObjectAddress = NetAddress),
                     'Pad net changed during review.');
        RequireRoute((A.X = AX) and (A.Y = AY) and (B.X = BX) and (B.Y = BY),
                     'Pad centers changed during review.');
        RequireRoute(not HasRoute(Board, A, B, Layer, Width), 'Track added during review.');
        try
            InsertTrack(Board, A, B, Layer, Width);
            RequireRoute(HasRoute(Board, A, B, Layer, Width), 'Track missing after insertion.');
        except
            ShowMessage('The copy may be partially edited. Close without saving and start from a fresh copy.');
            Raise;
        end;
        ShowMessage(Summary + 'One matching track read back in memory. Inspect, repour and run DRC before saving.');
    finally
        Lines.Free;
    end;
end;

procedure InspectRoute;
begin
    ReviewRoute(False);
end;

procedure ApplyRoute;
begin
    ReviewRoute(True);
end;
