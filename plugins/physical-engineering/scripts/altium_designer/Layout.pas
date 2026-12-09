{ Only staged PE-Layout copies. No script execution from data, document save or DRC.
  The two entry points share a full preflight and geometry readback. }

procedure CheckLayout(Condition, Explanation);
begin
    if not Condition then Raise(Explanation);
end;

procedure CheckToken(S, Alphabet);
var I;
begin
    CheckLayout((Length(S) > 0) and (Length(S) <= 64), 'Invalid layout token length.');
    for I := 1 to Length(S) do
        CheckLayout(Pos(Copy(S, I, 1), Alphabet) <> 0, 'Invalid character in request.');
end;

function Number(S, Minimum, Maximum);
begin
    CheckToken(S, '-0123456789');
    Result := StrToInt(S);
    CheckLayout((Result >= Minimum) and (Result <= Maximum), 'Number outside supported range.');
end;

function OffsetMM(S);
begin
    Result := MMsToCoord(Number(S, -1000000, 1000000) / 1000.0);
end;

function PositionText(Bounds, X, Y);
begin
    Result := '(' + FloatToStr(CoordToMMs(X - Bounds.Left)) + ', ' +
                    FloatToStr(CoordToMMs(Y - Bounds.Bottom)) + ')';
end;

procedure InsideBounds(Bounds, X, Y);
begin
    CheckLayout((X >= Bounds.Left) and (X <= Bounds.Right) and
                (Y >= Bounds.Bottom) and (Y <= Bounds.Top), 'Point outside board bounding box.');
end;

function ReadLayout(Board, Lines);
var Name, Picker;
begin
    Result := False;
    Name := ExtractFileName(Board.FileName);
    CheckLayout((Length(Name) = 49) and (Copy(Name, 1, 10) = 'PE-Layout-') and
                (Copy(Name, 43, 7) = '.PcbDoc'), 'Activate a staged PE-Layout board.');
    CheckToken(Copy(Name, 11, 32), '0123456789abcdef');
    Picker := TOpenDialog.Create(nil);
    try
        Picker.Title := 'Select the layout request beside the active board copy';
        Picker.Filter := 'Layout request|*.layout.txt';
        if not Picker.Execute then Exit;
        CheckLayout(CompareText(Picker.FileName, ChangeFileExt(Board.FileName, '.layout.txt')) = 0,
                    'Wrong request path for this board.');
        Lines.LoadFromFile(Picker.FileName);
    finally
        Picker.Free;
    end;
    CheckLayout((Lines.Count >= 9) and (Lines.Count <= 4244), 'Invalid request length.');
    CheckLayout((Lines.Strings[0] = 'PE-LAYOUT-1') and (Lines.Strings[1] = Name),
                'Wrong request version or board.');
    CheckLayout((Lines.Strings[2] = 'moves') or (Lines.Strings[2] = 'routes'), 'Unknown action.');
    Result := True;
end;

function CopperIterator(Board);
begin
    Result := Board.BoardIterator_Create;
    Result.AddFilter_ObjectSet(MkSet(eTrackObject, eViaObject, eArcObject, eFillObject,
                                    eRegionObject, ePolyObject));
    Result.AddFilter_LayerSet(AllLayers);
    Result.AddFilter_Method(eProcessAll);
end;

procedure RequireUnrouted(Board);
var It, Obj;
begin
    It := CopperIterator(Board);
    try
        Obj := It.FirstPCBObject;
        while Obj <> nil do
        begin
            CheckLayout(Obj.Net = nil, 'Move parts before adding assigned tracks, pours or other copper.');
            Obj := It.NextPCBObject;
        end;
    finally
        Board.BoardIterator_Destroy(It);
    end;
end;

function NearPoint(P, X, Y);
var Tolerance;
begin
    Tolerance := MMsToCoord(0.0005);
    Result := (Abs(P.X - X) <= Tolerance) and (Abs(P.Y - Y) <= Tolerance);
end;

function CheckMove(Board, Bounds, Lines, I, DoApply, Report);
var It, Obj, Part, Ref, X, Y, OldX, OldY;
begin
    Ref := Lines.Strings[I];
    Part := nil;
    It := Board.BoardIterator_Create;
    try
        It.AddFilter_ObjectSet(MkSet(eComponentObject));
        It.AddFilter_LayerSet(AllLayers);
        It.AddFilter_Method(eProcessAll);
        Obj := It.FirstPCBObject;
        while Obj <> nil do
        begin
            if CompareStr(Obj.Name.Text, Ref) = 0 then
            begin
                CheckLayout(Part = nil, 'Ambiguous component ' + Ref);
                Part := Obj;
            end;
            Obj := It.NextPCBObject;
        end;
    finally
        Board.BoardIterator_Destroy(It);
    end;
    CheckLayout(Part <> nil, 'Missing component ' + Ref);
    OldX := Bounds.Left + OffsetMM(Lines.Strings[I+1]);
    OldY := Bounds.Bottom + OffsetMM(Lines.Strings[I+2]);
    X := Bounds.Left + OffsetMM(Lines.Strings[I+3]);
    Y := Bounds.Bottom + OffsetMM(Lines.Strings[I+4]);
    CheckLayout((OldX <> X) or (OldY <> Y), 'Expected a change in placement.');
    InsideBounds(Bounds, X, Y);
    Report.Add(Ref + ' at ' + PositionText(Bounds, Part.X, Part.Y) +
               ', target ' + PositionText(Bounds, X, Y));
    Result := (Part.X = X) and (Part.Y = Y);
    if Result then Exit;
    CheckLayout(Part.Moveable, 'Locked component ' + Ref);
    CheckLayout(NearPoint(Part, OldX, OldY), 'Unexpected starting position for ' + Ref);
    if DoApply then
    begin
        PCBServer.SendMessageToRobots(Part.I_ObjectAddress, c_Broadcast, PCBM_BeginModify, c_NoEventData);
        try
            Part.MoveByXY(X - Part.X, Y - Part.Y);
        finally
            PCBServer.SendMessageToRobots(Part.I_ObjectAddress, c_Broadcast, PCBM_EndModify, c_NoEventData);
        end;
    end;
end;

function LayoutPad(Board, NetName, Ref, PadId);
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
                if (CompareStr(Pad.Component.Name.Text, Ref) = 0) and (CompareStr(Pad.Name, PadId) = 0) then
                begin
                    CheckLayout(Found = nil, 'Ambiguous pad ' + Ref + '.' + PadId);
                    Found := Pad;
                end;
            Pad := It.NextPCBObject;
        end;
    finally
        Board.BoardIterator_Destroy(It);
    end;
    CheckLayout(Count = 2, 'Expected exactly two pads on ' + NetName);
    CheckLayout(Found <> nil, 'Missing pad ' + Ref + '.' + PadId);
    CheckLayout(Found.Net <> nil, 'Pad has no net.');
    CheckLayout(CompareStr(Found.Net.Name, NetName) = 0, 'Pad net mismatch.');
    Result := Found;
end;

function XYKey(X, Y);
begin
    Result := IntToStr(X) + ',' + IntToStr(Y);
end;

function TrackKey(Layer, X1, Y1, X2, Y2);
begin
    if (X1 < X2) or ((X1 = X2) and (Y1 < Y2)) then
        Result := IntToStr(Layer) + ':' + XYKey(X1, Y1) + ':' + XYKey(X2, Y2)
    else
        Result := IntToStr(Layer) + ':' + XYKey(X2, Y2) + ':' + XYKey(X1, Y1);
end;

{ Match the entire set independent of iterator order or track direction.
  Reject partial edits, conflicting copper, duplicate objects and stale net lists. }
function Routed(Board, Net, Tracks, Vias, Width);
var It, Obj, Key, Idx, NT, NV, OnNet, Seen;
begin
    NT := 0;
    NV := 0;
    Seen := TStringList.Create;
    It := CopperIterator(Board);
    try
        Obj := It.FirstPCBObject;
        while Obj <> nil do
        begin
            OnNet := False;
            if Obj.Net <> nil then OnNet := Obj.Net.I_ObjectAddress = Net.I_ObjectAddress;
            if Obj.ObjectId = eTrackObject then
            begin
                Key := TrackKey(Obj.Layer, Obj.X1, Obj.Y1, Obj.X2, Obj.Y2);
                Idx := Tracks.IndexOf(Key);
                if Idx >= 0 then CheckLayout(OnNet, 'Another track already occupies a requested segment.');
                if OnNet then
                begin
                    CheckLayout((Idx >= 0) and (Obj.Width = Width), 'Unexpected track on ' + Net.Name);
                    CheckLayout(Seen.IndexOf(Key) < 0, 'Duplicate track on ' + Net.Name);
                    Seen.Add(Key);
                    NT := NT + 1;
                end;
            end
            else if Obj.ObjectId = eViaObject then
            begin
                Key := XYKey(Obj.X, Obj.Y);
                Idx := Vias.IndexOfName(Key);
                if Idx >= 0 then CheckLayout(OnNet, 'Another via already occupies this location.');
                if OnNet then
                begin
                    CheckLayout((Idx >= 0) and (Vias.Values[Key] = XYKey(Obj.Size, Obj.HoleSize)) and
                                (Obj.LowLayer = eTopLayer) and (Obj.HighLayer = eBottomLayer),
                                'Unexpected via on ' + Net.Name);
                    CheckLayout(Seen.IndexOf(Key) < 0, 'Duplicate via on ' + Net.Name);
                    Seen.Add(Key);
                    NV := NV + 1;
                end;
            end
            else CheckLayout(not OnNet, 'Other copper exists on ' + Net.Name);
            Obj := It.NextPCBObject;
        end;
    finally
        Seen.Free;
        Board.BoardIterator_Destroy(It);
    end;
    CheckLayout((NT = Net.GetPrimitiveCount(MkSet(eTrackObject))) and
                (NV = Net.GetPrimitiveCount(MkSet(eViaObject))), 'Net membership mismatch.');
    Result := (NT + NV) > 0;
    if Result then CheckLayout((Tracks.Count = NT) and (Vias.Count = NV), 'Partial route on ' + Net.Name);
end;

procedure AddPrimitive(Board, Net, Obj);
var Prior;
begin
    Prior := Net.GetPrimitiveCount(MkSet(Obj.ObjectId));
    Obj.Net := Net;
    Board.AddPCBObject(Obj);
    PCBServer.SendMessageToRobots(Board.I_ObjectAddress, c_Broadcast, PCBM_BoardRegisteration, Obj.I_ObjectAddress);
    if Net.GetPrimitiveCount(MkSet(Obj.ObjectId)) = Prior then Net.RegisterWithGroupWarehouse(Obj);
    CheckLayout(Net.GetPrimitiveCount(MkSet(Obj.ObjectId)) = Prior + 1, 'Net registration failed.');
end;

procedure AddSegment(Board, Net, Layer, Width, X1, Y1, X2, Y2);
var Track;
begin
    Track := PCBServer.PCBObjectFactory(eTrackObject, eNoDimension, eCreate_Default);
    CheckLayout(Track <> nil, 'Failed to allocate a track.');
    Track.Layer := Layer;
    Track.Width := Width;
    Track.X1 := X1;
    Track.Y1 := Y1;
    Track.X2 := X2;
    Track.Y2 := Y2;
    AddPrimitive(Board, Net, Track);
end;

procedure AddVia(Board, Net, X, Y, Diameter, Hole);
var Via;
begin
    Via := PCBServer.PCBObjectFactory(eViaObject, eNoDimension, eCreate_Default);
    CheckLayout(Via <> nil, 'Failed to allocate a via.');
    Via.X := X;
    Via.Y := Y;
    Via.LowLayer := eTopLayer;
    Via.HighLayer := eBottomLayer;
    Via.Size := Diameter;
    Via.HoleSize := Hole;
    AddPrimitive(Board, Net, Via);
end;

function CheckPath(Board, Bounds, Lines, I, N, DoApply, Report, Used);
var A, B, NetName, Layer, Width, UseEndpoints, Tracks, Vias, Points, J, K, X, Y, PX, PY, D, H, Key, Pad;
begin
    NetName := Lines.Strings[I];
    A := LayoutPad(Board, NetName, Lines.Strings[I+1], Lines.Strings[I+2]);
    B := LayoutPad(Board, NetName, Lines.Strings[I+3], Lines.Strings[I+4]);
    CheckLayout(A.Net.I_ObjectAddress = B.Net.I_ObjectAddress, 'The pads have different net objects.');
    CheckLayout((A.X <> B.X) or (A.Y <> B.Y), 'Expected distinct pad centres.');
    CheckLayout((Lines.Strings[I+5] = 'Top Layer') or (Lines.Strings[I+5] = 'Bottom Layer'), 'Bad layer.');
    if Lines.Strings[I+5] = 'Top Layer' then Layer := eTopLayer else Layer := eBottomLayer;
    Width := MMsToCoord(Number(Lines.Strings[I+6], 50, 1000) / 1000.0);
    UseEndpoints := Number(Lines.Strings[I+7], 0, 1);
    Report.Add(NetName + ' ' + Lines.Strings[I+1] + '.' + Lines.Strings[I+2] + ' to ' +
               Lines.Strings[I+3] + '.' + Lines.Strings[I+4] + ', ' + Lines.Strings[I+5] +
               ', ' + Lines.Strings[I+6] + ' um, ' + IntToStr(N - 1) + ' segments');
    Tracks := TStringList.Create;
    Vias := TStringList.Create;
    Points := TStringList.Create;
    try
        for J := 0 to N - 1 do
        begin
            K := I + 9 + J * 4;
            X := Bounds.Left + OffsetMM(Lines.Strings[K]);
            Y := Bounds.Bottom + OffsetMM(Lines.Strings[K+1]);
            D := Number(Lines.Strings[K+2], 0, 3000);
            H := Number(Lines.Strings[K+3], 0, 2000);
            if (J = 0) or (J = N - 1) then
            begin
                CheckLayout((D = 0) and (H = 0), 'Via at endpoint.');
                if J = 0 then Pad := A else Pad := B;
                if UseEndpoints = 1 then CheckLayout(NearPoint(Pad, X, Y), 'Endpoint differs from pad centre.');
                CheckLayout((Pad.Layer = Layer) or (Pad.Layer = eMultiLayer), 'Incompatible pad layer.');
                X := Pad.X;
                Y := Pad.Y;
            end;
            InsideBounds(Bounds, X, Y);
            Key := XYKey(X, Y);
            CheckLayout(Points.IndexOf(Key) < 0, 'Repeated waypoint or pad.');
            Points.Add(Key);
            Report.Add('  ' + PositionText(Bounds, X, Y));
            if J > 0 then
            begin
                Key := TrackKey(Layer, PX, PY, X, Y);
                CheckLayout(Used.IndexOf(Key) < 0, 'Overlapping requested segments.');
                Used.Add(Key);
                Tracks.Add(Key);
                if DoApply then AddSegment(Board, A.Net, Layer, Width, PX, PY, X, Y);
            end;
            if (D <> 0) or (H <> 0) then
            begin
                CheckLayout((D >= 100) and (H >= 50) and (D > H), 'Invalid via dimensions.');
                Key := XYKey(X, Y);
                CheckLayout(Used.IndexOf(Key) < 0, 'Repeated via location.');
                Used.Add(Key);
                Report.Add('  via diameter/hole um ' + IntToStr(D) + '/' + IntToStr(H));
                D := MMsToCoord(D / 1000.0);
                H := MMsToCoord(H / 1000.0);
                Vias.Add(Key + '=' + XYKey(D, H));
                if DoApply then AddVia(Board, A.Net, X, Y, D, H);
                if Layer = eTopLayer then Layer := eBottomLayer else Layer := eTopLayer;
            end;
            PX := X;
            PY := Y;
        end;
        if DoApply then
        begin
            A.Net.ConnectivelyInValidate;
            A.Net.Rebuild;
            Result := True;
        end
        else Result := Routed(Board, A.Net, Tracks, Vias, Width);
    finally
        Points.Free;
        Vias.Free;
        Tracks.Free;
    end;
end;

function LayoutPass(Board, Lines, DoApply, Report);
var Bounds, Used, Names, Moves, Count, I, J, K, N, Present, Done, Token;
begin
    Bounds := Board.BoardOutline.BoundingRectangle;
    Moves := Lines.Strings[2] = 'moves';
    Count := Number(Lines.Strings[3], 1, 16);
    if Moves then RequireUnrouted(Board);
    Report.Clear;
    Report.Add(ExtractFileName(Board.FileName) + ' / ' + Lines.Strings[2] + ' / mm from outline lower left');
    Used := TStringList.Create;
    Names := TStringList.Create;
    try
        Done := 0;
        I := 4;
        for J := 1 to Count do
        begin
            CheckLayout(I + 4 < Lines.Count, 'Truncated layout request.');
            CheckLayout(Names.IndexOf(Lines.Strings[I]) < 0, 'Repeated component or net.');
            Names.Add(Lines.Strings[I]);
            for K := I to I + 4 do
            begin
                Token := Lines.Strings[K];
                if (K = I) and (not Moves) and (Copy(Token, 1, 1) = '/') then Token := Copy(Token, 2, Length(Token));
                CheckToken(Token, 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_+-');
                if Moves then Break;
            end;
            if Moves then
            begin
                Present := CheckMove(Board, Bounds, Lines, I, DoApply, Report);
                I := I + 5;
            end
            else
            begin
                CheckLayout(I + 8 < Lines.Count, 'Truncated route.');
                N := Number(Lines.Strings[I+8], 2, 64);
                CheckLayout(I + 9 + 4 * N <= Lines.Count, 'Truncated waypoint list.');
                Present := CheckPath(Board, Bounds, Lines, I, N, DoApply, Report, Used);
                I := I + 9 + 4 * N;
            end;
            if Present then Done := Done + 1;
        end;
        CheckLayout(I = Lines.Count, 'Unexpected request data.');
        CheckLayout((Done = 0) or (Done = Count), 'Only part of this plan is present. Use a fresh copy.');
        Result := Done = Count;
        if Result then Report.Add('MATCHED all requested geometry.')
        else Report.Add('PENDING. No requested changes present.');
    finally
        Names.Free;
        Used.Free;
    end;
end;

procedure ReviewLayout(DoApply);
var Board, Current, Lines, Report, Present, Path, Summary, BoardPath;
begin
    CheckLayout(PCBServer <> nil, 'Open the staged PCB copy.');
    Board := PCBServer.GetCurrentPCBBoard;
    CheckLayout(Board <> nil, 'Activate the staged PCB copy.');
    CheckLayout(not Board.IsLibrary, 'Expected a board document.');
    BoardPath := Board.FileName;
    Lines := TStringList.Create;
    Report := TStringList.Create;
    try
        if not ReadLayout(Board, Lines) then Exit;
        Present := LayoutPass(Board, Lines, False, Report);
        Summary := Board.FileName + #13#10 + Lines.Strings[3] + ' ' + Lines.Strings[2] + #13#10;
        if not DoApply then
        begin
            if Present then Path := ChangeFileExt(Board.FileName, '.matched.txt')
            else Path := ChangeFileExt(Board.FileName, '.pending.txt');
            if Length(Report.Text) <= 1200 then ShowMessage(Report.Text)
            else ShowMessage(Summary + Report.Strings[Report.Count - 1] + ' Export details for review.');
            if not FileExists(Path) then
                if MessageDlg('Write geometry inspection (not DRC) to ' + Path + '?',
                              mtConfirmation, MkSet(mbYes, mbNo), 0) = mrYes then
                    Report.SaveToFile(Path);
            Exit;
        end;
        if Present then
        begin
            ShowMessage(Summary + 'All requested geometry already present. No change.');
            Exit;
        end;
        if Length(Report.Text) <= 1200 then Summary := BoardPath + #13#10 + Report.Text;
        if MessageDlg(Summary + 'Apply the reviewed plan to this copy? Clearance is unchecked. No automatic save.',
                      mtConfirmation, MkSet(mbYes, mbNo), 0) <> mrYes then Exit;
        Current := PCBServer.GetCurrentPCBBoard;
        CheckLayout(Current <> nil, 'Board closed.');
        CheckLayout(Current.I_ObjectAddress = Board.I_ObjectAddress, 'Active board changed.');
        CheckLayout(CompareStr(Current.FileName, BoardPath) = 0, 'Board path changed.');
        Summary := Report.Text;
        Present := LayoutPass(Current, Lines, False, Report);
        CheckLayout((not Present) and (Report.Text = Summary), 'Plan or board changed during review.');
        try
            PCBServer.PreProcess;
            try
                Present := LayoutPass(Current, Lines, True, Report);
            finally
                PCBServer.PostProcess;
            end;
            Current.ViewManager_FullUpdate;
            CheckLayout(LayoutPass(Current, Lines, False, Report), 'Edits missing after apply.');
        except
            ShowMessage('Partial edits possible. Close without saving and stage a fresh copy.');
            Raise;
        end;
        ShowMessage('Geometry matched in memory. Review, repour, check DRC, then save and reopen for InspectLayout.');
    finally
        Report.Free;
        Lines.Free;
    end;
end;

procedure InspectLayout;
begin
    ReviewLayout(False);
end;

procedure ApplyLayout;
begin
    ReviewLayout(True);
end;
