
## Letters3D Engine (Генератор объемных 3D-букв и логотипов)


Описание программы:
Letters3D Engine — это специализированный производственный комплекс для быстрой подготовки объемных световых букв и логотипов к 3D-печати напрямую из векторного макета CorelDRAW без ручного 3D-моделирования.

![](4.png)

![](2.png)

Основные возможности

• Работа в один клик из CorelDRAW: Выделенные буквы или логотипы автоматически переводятся в кривые, очищаются от микроразрывов и передаются в генератор без сохранения промежуточных файлов вручную.

• Точная технологическая геометрия:

• Формирование внешнего корпуса (основы) с заданной толщиной стенок, сплошным дном и четвертью (посадочной полкой) в верхней части для плотной вклейки лицевого акрила.
	
• Автоматическое построение светоотражающих внутренних вставок на дно с технологическим зазором.
	
• Учет внутренних островков (в буквах «А», «О», «Р», «Я», «В» и сложных логотипах) и привязка диакритических знаков («Й», «Ё»).
	
• Умная расстановка отверстий под проводку: Автоматически находит ближайшие точки между соседними буквами и сверлит сквозные отверстия в дне и вставках на безопасном отступе от бортов.

• Автоматическая нумерация элементов логотипа: Программа сама отличает ровный текст от составных графических логотипов. Для логотипов на внутреннем дне основы и сверху на белой вставке 
вдавливаются порядковые номера (01, 02, 03...) для безошибочной сборки.


• Умная раскладка под разные 3D-принтеры:

• Автоматически подбирает оптимальный угол поворота (включая укладку по диагонали стола) для вытянутых элементов.
	
• Компактно группирует черные основы и белые вставки (со сдвигом вверх на 50 мм) под рабочие зоны столов Bambu Lab (256×256 мм) и Creality Ender-5 Max (400×400 мм).

• Калькулятор расхода пластика PETG: Сразу после генерации выводит точный вес отдельно для черного PETG (основы), белого PETG (вставки) и общий вес заказа.

![](1.png)


![](3.png)

### Инструкция по установке и настройке



Для работы комплекса на целевом компьютере должны быть установлены CorelDRAW и слайсеры (Bambu Studio и/или OrcaSlicer). Установка Python и FreeCAD на рабочие ПК не требуется.

Шаг 1. Размещение файлов движка

1. Создайте на диске C: папку C:\3D_Macros.
2. Скопируйте внутрь неё папку LettersEngine целиком (в ней должен находиться исполняемый файл LettersEngine.exe и служебная папка _internal с библиотеками).
   
	• Итоговый путь к запускаемому файлу должен выглядеть так: C:\3D_Macros\LettersEngine\LettersEngine.exe.

	• Примечание: Не выносите LettersEngine.exe из этой папки отдельно от _internal, иначе программа не найдёт библиотеки.



Шаг 2. Установка макроса и окна настроек в CorelDRAW

1. Запустите CorelDRAW и откройте редактор макросов нажатием клавиш Alt + F11.
2. В левом окне Project раскройте ветку GlobalMacros.
3. Создание окна настроек (frmLetters3D):
   
	• В верхнем меню нажмите Insert -> UserForm.

	• Нажмите F4 (откроется панель свойств Properties) и измените поле (Name) с UserForm1 на frmLetters3D.

	• Дважды кликните по пустой серой форме, удалите весь текст и вставьте полный код формы (с программной генерацией всех 13 полей).

```
Option Explicit
Public IsConfirmed As Boolean
Private Ctrls As Object
Private WithEvents bOk As MSForms.CommandButton
Private WithEvents bCancel As MSForms.CommandButton

Private Function RuF(ByVal codes As String) As String
    Dim arr() As String, i As Long
    arr = Split(codes, " ")
    For i = LBound(arr) To UBound(arr)
        If arr(i) <> "" Then RuF = RuF & ChrW(CLng(arr(i)))
    Next i
End Function

Public Function GetVal(ByVal key As String) As String
    GetVal = Replace(Trim(Ctrls(key).Value), ",", ".")
End Function

Public Function GetIdx(ByVal key As String) As Long
    GetIdx = Ctrls(key).ListIndex
End Function

Private Sub AddField(ByVal key As String, ByVal labelCodes As String, ByVal defVal As String, ByVal col As Integer, ByVal row As Integer)
    Dim xBase As Single, yBase As Single
    xBase = IIf(col = 1, 14, 240)
    yBase = 14 + (row - 1) * 28
    
    Dim lbl As MSForms.Label
    Set lbl = Me.Controls.Add("Forms.Label.1", "lbl_" & key)
    lbl.Caption = RuF(labelCodes)
    lbl.Left = xBase: lbl.Top = yBase + 3: lbl.Width = 145: lbl.Height = 18
    
    Dim txt As MSForms.TextBox
    Set txt = Me.Controls.Add("Forms.TextBox.1", "txt_" & key)
    txt.Value = defVal
    txt.Left = xBase + 150: txt.Top = yBase: txt.Width = 60: txt.Height = 20
    Ctrls.Add key, txt
End Sub

Private Sub UserForm_Initialize()
    IsConfirmed = False
    Set Ctrls = CreateObject("Scripting.Dictionary")
    
    Me.Caption = RuF("1055 1086 1083 1085 1099 1077 32 1085 1072 1089 1090 1088 1086 1081 1082 1080 32 51 68 45 1073 1091 1082 1074")
    Me.Width = 475
    Me.Height = 325
    
    ' Левая колонка: геометрия
    AddField "RIM_H", "1042 1099 1089 1086 1090 1072 32 1073 1086 1088 1090 1072 32 40 1084 1084 41 58", "60", 1, 1
    AddField "FLOOR_H", "1058 1086 1083 1097 1080 1085 1072 32 1076 1085 1072 32 40 1084 1084 41 58", "1.6", 1, 2
    AddField "OFFSET", "1054 1090 1089 1090 1091 1087 32 1089 1090 1077 1085 1082 1080 32 177 32 40 1084 1084 41 58", "0.8", 1, 3
    AddField "STEP", "1043 1083 1091 1073 1080 1085 1072 32 1087 1072 1079 1072 32 1072 1082 1088 1080 1083 1072 32 40 1084 1084 41 58", "3.0", 1, 4
    AddField "GAP", "1047 1072 1079 1086 1088 32 1074 1089 1090 1072 1074 1082 1080 32 40 1084 1084 41 58", "0.5", 1, 5
    AddField "INS_H", "1042 1099 1089 1086 1090 1072 32 1074 1089 1090 1072 1074 1082 1080 32 40 1084 1084 41 58", "1.0", 1, 6
    AddField "HOLE_D", "1054 1090 1074 1077 1088 1089 1090 1080 1103 44 32 1084 1084 32 40 48 61 1085 1077 1090 41 58", "4", 1, 7
    
    ' Правая колонка: маркировка, столы и пластик
    AddField "MARK_DEPTH", "1043 1083 1091 1073 1080 1085 1072 32 1085 1086 1084 1077 1088 1072 32 40 1084 1084 41 58", "0.2", 2, 1
    AddField "MARK_H", "1042 1099 1089 1086 1090 1072 32 1094 1080 1092 1088 32 40 1084 1084 41 58", "6.0", 2, 2
    AddField "BAMBU_PL", "1057 1090 1086 1083 32 66 97 109 98 117 32 40 1084 1084 41 58", "250", 2, 3
    AddField "ENDER_PL", "1057 1090 1086 1083 32 69 110 100 101 114 32 40 1084 1084 41 58", "395", 2, 4
    AddField "DENSITY", "1055 1083 1086 1090 1085 1086 1089 1090 1100 32 80 69 84 71 58", "1.27", 2, 5
    AddField "COEFF", "1050 1086 1101 1092 1092 46 32 1074 1077 1089 1072 58", "1.0", 2, 6
    
    ' Списки выбора
    Dim lblS As MSForms.Label
    Set lblS = Me.Controls.Add("Forms.Label.1", "lblS")
    lblS.Caption = RuF("1057 1083 1072 1081 1089 1077 1088 58")
    lblS.Left = 14: lblS.Top = 216: lblS.Width = 75
    
    Dim cmbS As MSForms.ComboBox
    Set cmbS = Me.Controls.Add("Forms.ComboBox.1", "cmbS")
    cmbS.Left = 90: cmbS.Top = 213: cmbS.Width = 140: cmbS.Style = fmStyleDropDownList
    cmbS.AddItem "1 - " & RuF("1040 1074 1090 1086")
    cmbS.AddItem "2 - Bambu Studio"
    cmbS.AddItem "3 - OrcaSlicer"
    cmbS.AddItem "4 - " & RuF("1058 1086 1083 1100 1082 1086 32 51 77 70")
    cmbS.ListIndex = 0
    Ctrls.Add "SLICER", cmbS
    
    Dim lblM As MSForms.Label
    Set lblM = Me.Controls.Add("Forms.Label.1", "lblM")
    lblM.Caption = RuF("1053 1091 1084 1077 1088 1072 1094 1080 1103 58")
    lblM.Left = 240: lblM.Top = 216: lblM.Width = 75
    
    Dim cmbM As MSForms.ComboBox
    Set cmbM = Me.Controls.Add("Forms.ComboBox.1", "cmbM")
    cmbM.Left = 315: cmbM.Top = 213: cmbM.Width = 135: cmbM.Style = fmStyleDropDownList
    cmbM.AddItem RuF("1040 1074 1090 1086 32 40 1083 1086 1075 1086 1090 1080 1087 1099 41")
    cmbM.AddItem RuF("1042 1089 1077 1075 1076 1072")
    cmbM.AddItem RuF("1053 1080 1082 1086 1075 1076 1072")
    cmbM.ListIndex = 0
    Ctrls.Add "MARK", cmbM
    
    ' Кнопки
    Set bOk = Me.Controls.Add("Forms.CommandButton.1", "bOk")
    bOk.Caption = RuF("1057 1086 1079 1076 1072 1090 1100 32 51 68")
    bOk.Left = 120: bOk.Top = 252: bOk.Width = 105: bOk.Height = 26
    bOk.Default = True
    
    Set bCancel = Me.Controls.Add("Forms.CommandButton.1", "bCancel")
    bCancel.Caption = RuF("1054 1090 1084 1077 1085 1072")
    bCancel.Left = 240: bCancel.Top = 252: bCancel.Width = 105: bCancel.Height = 26
    bCancel.Cancel = True
End Sub

Private Sub bOk_Click()
    IsConfirmed = True
    Me.Hide
End Sub

Private Sub bCancel_Click()
    IsConfirmed = False
    Me.Hide
End Sub
```


Нажмите Ctrl + S в редакторе VBA, чтобы сохранить изменения.

4. Добавление основного модуля (ExportLettersTo3D):
   
	• В верхнем меню нажмите Insert -> Module (или откройте существующий модуль в GlobalMacros -> Modules).

	• Вставьте в него код макроса ExportLettersTo3D (Части 1–4).

```
Option Explicit

' === CHAST 1: DEKODER KIRILLITSY I KONSTANTY ===
Function Ru(ByVal codes As String) As String
    ' Preobrazuet stroku Unicode-kodov (naprimer "1041 1091") v russkiy tekst
    Dim arr() As String, i As Long
    arr = Split(codes, " ")
    For i = LBound(arr) To UBound(arr)
        If arr(i) <> "" Then Ru = Ru & ChrW(CLng(arr(i)))
    Next i
End Function

' === CHAST 2: PROVERKI, OKNO NASTROEK I VYBOR FAYLA ===
Sub ExportLettersTo3D()
    ' Ukazhite tochnyy put k vashemu skompilрованному dvizhku LettersEngine.exe
    Const ENGINE_EXE As String = "C:\3D_Macros\LettersEngine\LettersEngine.exe"
    Const TEMP_DIR   As String = "C:\3D_Macros"
    Const TEMP_DXF   As String = "C:\3D_Macros\temp_corel.dxf"

    Dim sTitle As String
    sTitle = "3D " & Ru("1041 1091 1082 1074 1099") ' "3D Bukvy"

    ' 1. Proveryaem, vydeleny li obyekty v makete
    If ActiveSelection.Shapes.Count = 0 Then
        ' "Vydelite bukvy pered zapuskom makrosa!"
        MsgBox Ru("1042 1099 1076 1077 1083 1080 1090 1077 32 1073 1091 1082 1074 1099 32 1087 1077 1088 1077 1076 32 1079 1072 1087 1091 1089 1082 1086 1084 32 1084 1072 1082 1088 1086 1089 1072 33"), vbExclamation, sTitle
        Exit Sub
    End If

    ' 2. Proveryaem nalichie dvizhka LettersEngine.exe
    Dim fso As Object
    Set fso = CreateObject("Scripting.FileSystemObject")
    If Not fso.FileExists(ENGINE_EXE) Then
        ' "Ne nayden LettersEngine.exe:"
        MsgBox Ru("1053 1077 32 1085 1072 1081 1076 1077 1085 32") & "LettersEngine.exe:" & vbCrLf & ENGINE_EXE, vbCritical, Ru("1054 1096 1080 1073 1082 1072")
        Exit Sub
    End If

    ' 3. Otkryvaem edinoe okno nastroek
    Dim dlg As New frmLetters3D
    dlg.Show
    If Not dlg.IsConfirmed Then
        Unload dlg
        Exit Sub
    End If

    ' 4. Zaprashivaem put dlya sohraneniya itogovogo .3mf
    Dim strH As String, out3mf As String
    strH = dlg.GetVal("RIM_H")
    ' "Sohranit 3MF"
    out3mf = CorelScriptTools.GetFileBox("3MF Files (*.3mf)|*.3mf", Ru("1057 1086 1093 1088 1072 1085 1080 1090 1100 32 51 77 70"), 1, "Letters_H" & strH & ".3mf")
    If out3mf = "" Then
        Unload dlg
        Exit Sub
    End If
    If LCase(Right(out3mf, 4)) <> ".3mf" Then out3mf = out3mf & ".3mf"

    If Not fso.FolderExists(TEMP_DIR) Then fso.CreateFolder TEMP_DIR

    ' === CHAST 3: EKSPORT KONTUROV V DXF ===
    Dim oldUnit As cdrUnit
    oldUnit = ActiveDocument.Unit
    ActiveDocument.Unit = cdrMillimeter
    ActiveDocument.ReferencePoint = cdrCenter

    ' Dubliruem vydelenie, perevodim tekst v krivye i eksportiruem
    Dim dupRange As ShapeRange
    Set dupRange = ActiveSelectionRange.Duplicate
    dupRange.ConvertToCurves
    dupRange.CreateSelection

    Dim expFilter As ExportFilter
    Set expFilter = ActiveDocument.ExportEx(TEMP_DXF, cdrDXF, cdrSelection)
    expFilter.Finish

    ' Udalyaem vremennyy dublikat i vozvrashchaem iskhodnye edinitsy dokumenta
    dupRange.Delete
    ActiveDocument.Unit = oldUnit

    ' === CHAST 4: PEREDACHA PARAMETROV I ZAPUSK DVIZHKA ===
    Dim strSlicer As String, strMark As String

    Select Case dlg.GetIdx("SLICER")
        Case 0: strSlicer = "AUTO"
        Case 1: strSlicer = "BAMBU"
        Case 2: strSlicer = "ORCA"
        Case 3: strSlicer = "NONE"
        Case Else: strSlicer = "AUTO"
    End Select

    Select Case dlg.GetIdx("MARK")
        Case 0: strMark = "AUTO"
        Case 1: strMark = "ALWAYS"
        Case 2: strMark = "NEVER"
        Case Else: strMark = "AUTO"
    End Select

    Dim wsh As Object, env As Object
    Set wsh = CreateObject("WScript.Shell")
    Set env = wsh.Environment("PROCESS")

    ' Peredaem puti i rezhimy
    env("COREL_DXF_PATH") = TEMP_DXF
    env("COREL_OUT_3MF") = out3mf
    env("COREL_SLICER") = strSlicer
    env("COREL_MARK") = strMark

    ' Peredaem vse 13 geometricheskih i proizvodstvennyh parametrov iz formy
    env("COREL_RIM_H") = dlg.GetVal("RIM_H")
    env("COREL_FLOOR_H") = dlg.GetVal("FLOOR_H")
    env("COREL_OFFSET") = dlg.GetVal("OFFSET")
    env("COREL_STEP") = dlg.GetVal("STEP")
    env("COREL_GAP") = dlg.GetVal("GAP")
    env("COREL_INS_H") = dlg.GetVal("INS_H")
    env("COREL_HOLE_D") = dlg.GetVal("HOLE_D")
    env("COREL_MARK_DEPTH") = dlg.GetVal("MARK_DEPTH")
    env("COREL_MARK_H") = dlg.GetVal("MARK_H")
    env("COREL_BAMBU_PL") = dlg.GetVal("BAMBU_PL")
    env("COREL_ENDER_PL") = dlg.GetVal("ENDER_PL")
    env("COREL_DENSITY") = dlg.GetVal("DENSITY")
    env("COREL_COEFF") = dlg.GetVal("COEFF")

    ' Osvobozhdaem pamyat formy i zapuskaem LettersEngine.exe v skrytom rezhime (0)
    Unload dlg
    wsh.Run """" & ENGINE_EXE & """", 0, False
End Sub
```



5. Нажмите Ctrl + S в редакторе VBA, чтобы сохранить изменения, и закройте окно редактора.

Шаг 3. Вывод кнопки запуска на панель инструментов

1. В CorelDRAW откройте меню Инструменты (Tools) -> Настройка (Customization) (или Параметры -> Настройка).
2. Перейдите в раздел Команды (Commands) и в выпадающем списке сверху выберите Макросы (Macros).
3. Найдите в списке команду GlobalMacros...ExportLettersTo3D.
4. Справа на вкладке Внешний вид (Appearance):
   
	• В поле Заголовок (Caption) впишите название кнопки, например: 3D Буквы.
	
	• Нажмите Импорт (Import) (или выберите любую стандартную иконку), чтобы задать значок кнопки.

6. Перетащите макрос мышкой на верхнюю панель инструментов CorelDRAW и нажмите ОК.
7. Обязательно закрепите настройки: в верхнем меню нажмите Инструменты (Tools) -> Сохранить настройки по умолчанию (Save Settings As Default) и один раз штатно закройте CorelDRAW через Файл -> Выход.


### Инструкция по сборке LettersEngine.exe из исходного кода


Шаг 1. Подготовка Python и библиотек

1. Убедитесь, что на компьютере установлен Python (версии 3.10–3.12) с галочкой Add Python to PATH при установке.
2. Откройте командную строку (Win + R -> введите cmd -> Enter) и установите все необходимые библиотеки одной командой:

```
pip install ezdxf shapely trimesh numpy mapbox_earcut networkx lxml pyinstaller
```


Шаг 2. Проверка исходного кода (LettersEngine.py)

1. Создайте папку C:\3D_Macros (если её ещё нет) и поместите туда файл LettersEngine.py, собранный из актуальных Блоков 1–6.
2. Перед сборкой проверьте три важных момента в коде:
   
	• Блок 1: пути BAMBU_PATH и ORCA_PATH должны совпадать с реальным расположением ваших слайсеров на диске.
	
	• Блок 3: в функции get_hole_near_neighbor должен стоять приоритет нижней точки YMin (чтобы отверстия на вертикальных стойках ставились внизу).
	
	• Блок 4: в функции triangulate_and_extrude не должно быть вызова mesh.fix_normals() (чтобы сборка не требовала установки тяжелой библиотеки scipy).


Шаг 3. Компиляция в режим --onedir (без ошибок временных папок)

1. В командной строке перейдите в папку с исходником и запустите сборку:

```
cd /d C:\3D_Macros
pyinstaller --onedir --noconsole --hidden-import=networkx --hidden-import=mapbox_earcut --name LettersEngine LettersEngine.py
```

(Режим --onedir используется специально вместо --onefile, чтобы при запуске слайсеров не появлялось системное предупреждение Failed to remove temporary directory _MEI).
2. Дождитесь окончания сборки (сообщение Building COLLECT COLLECT-00.toc completed successfully).

Шаг 4. Размещение скомпилированной программы

1. Откройте папку C:\3D_Macros\dist\ — внутри неё будет лежать готовая папка LettersEngine (содержащая LettersEngine.exe и вложенную папку _internal).
2. Переместите папку LettersEngine целиком в корень `C:\3D_Macros\`.

	• Итоговый рабочий путь к программе: `C:\3D_Macros\LettersEngine\LettersEngine.exe`.
	
	• Важно: Не перемещайте LettersEngine.exe отдельно от папки _internal — они всегда должны лежать вместе.

4. Временные папки build, dist и файл LettersEngine.spec в C:\3D_Macros можно удалить — для работы программы они больше не нужны.

Шаг 5. Проверка пути в макросе CorelDRAW

Убедитесь, что в редакторе макросов CorelDRAW (Alt + F11 -> GlobalMacros -> основной модуль ExportLettersTo3D) в начале Части 2 прописан актуальный путь внутри папки:

```
Const ENGINE_EXE As String = "C:\3D_Macros\LettersEngine\LettersEngine.exe"
```

Как пересобирать программу после будущих правок кода

Если вы измените любую строку в `C:\3D_Macros\LettersEngine.py`:
1. Удалите старую папку `C:\3D_Macros\LettersEngine`.
2. Снова выполните команду компиляции из Шага 3 и скопируйте новую папку из dist\LettersEngine в C:\3D_Macros\. Макрос в CorelDRAW менять при этом не нужно.

