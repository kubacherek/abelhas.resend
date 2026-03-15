#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# ==========================================
# soap.py
# ==========================================

from itertools import groupby
from xml.dom.minidom import Document
import xml.parsers.expat
import copy


class SOAP(object):
    def __init__(self):
        pass
    
    def soap_xml_to_dict(self, xml):
        return parse(xml)
    
    def soap_dict_to_xml(self, soap_dict, method):
        '''
        method = i.e Auth
        '''
        xml  = dict2xml(soap_dict)
        text = xml.replace("<ROOT>", "")
        text = text.replace("</ROOT>", "")
        prefix = """<?xml version="1.0" encoding="UTF-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>"""
        prefix += "<" + method + ' xmlns="http://chomikuj.pl/"' + '>'
        suffix = "</" + method + ">"
        suffix += """</s:Body></s:Envelope>"""
        return prefix + text + suffix
    







###################################################################    

def dict2xml(xml_list):
    if type(xml_list) == list:
        return "".join([dict2xml(i) for i in xml_list])
    elif type(xml_list) == tuple:
        return "<" + xml_list[0] + ">" + dict2xml(xml_list[1])  + "</" + xml_list[0] + ">"
    else:
        return str(xml_list)


##################################################################

__author__ = 'Martin Blech'
__version__ = '0.1.dev'
__license__ = 'MIT'

class ParsingInterrupted(Exception): pass

class DictSAXHandler:
    def __init__(self,
            item_depth=0,
            xml_attribs=True,
            item_callback=lambda *args: True,
            attr_prefix='@',
            cdata_key='#text',
            force_cdata=False):
        self.path = []
        self.stack = []
        self.data = None
        self.item = None
        self.item_depth = item_depth
        self.xml_attribs = xml_attribs
        self.item_callback = item_callback
        self.attr_prefix = attr_prefix;
        self.cdata_key = cdata_key
        self.force_cdata = force_cdata

    def startElement(self, name, attrs):
        self.path.append((name, attrs or None))
        if len(self.path) > self.item_depth:
            self.stack.append((self.item, self.data))
            attrs = dict((self.attr_prefix+key, value)
                    for (key, value) in list(attrs.items()))
            self.item = self.xml_attribs and attrs or None
            self.data = None
    
    def endElement(self, name):
        if len(self.path) == self.item_depth:
            item = self.item
            if item is None:
                item = self.data
            should_continue = self.item_callback(self.path, item)
            if not should_continue:
                raise ParsingInterrupted()
        if len(self.stack):
            item, data = self.item, self.data
            self.item, self.data = self.stack.pop()
            if self.force_cdata and item is None:
                item = {}
            if item is not None:
                if data:
                    item[self.cdata_key] = data
                self.push_data(name, item)
            else:
                self.push_data(name, data)
        else:
            self.item = self.data = None
        self.path.pop()

    def characters(self, data):
        if data.strip():
            if not self.data:
                self.data = data
            else:
                self.data += data

    def push_data(self, key, data):
        if self.item is None:
            self.item = {}
        try:
            value = self.item[key]
            if isinstance(value, list):
                value.append(data)
            else:
                self.item[key] = [value, data]
        except KeyError:
            self.item[key] = data

def parse(xml_input, *args, **kwargs):
    """Parse the given XML input and convert it into a dictionary.

    `xml_input` can either be a `string` or a file-like object.

    If `xml_attribs` is `True`, element attributes are put in the dictionary
    among regular child elements, using `@` as a prefix to avoid collisions. If
    set to `False`, they are just ignored.

    Simple example::

        >>> doc = xmltodict.parse(\"\"\"
        ... <a prop="x">
        ...   <b>1</b>
        ...   <b>2</b>
        ... </a>
        ... \"\"\")
        >>> doc['a']['@prop']
        u'x'
        >>> doc['a']['b']
        [u'1', u'2']

    If `item_depth` is `0`, the function returns a dictionary for the root
    element (default behavior). Otherwise, it calls `item_callback` every time
    an item at the specified depth is found and returns `None` in the end
    (streaming mode).

    The callback function receives two parameters: the `path` from the document
    root to the item (name-attribs pairs), and the `item` (dict). If the
    callback's return value is false-ish, parsing will be stopped with the
    :class:`ParsingInterrupted` exception.

    Streaming example::

        >>> def handle(path, item):
        ...     print 'path:%s item:%s' % (path, item)
        ...     return True
        ... 
        >>> xmltodict.parse(\"\"\"
        ... <a prop="x">
        ...   <b>1</b>
        ...   <b>2</b>
        ... </a>\"\"\", item_depth=2, item_callback=handle)
        path:[(u'a', {u'prop': u'x'}), (u'b', None)] item:1
        path:[(u'a', {u'prop': u'x'}), (u'b', None)] item:2

    """
    handler = DictSAXHandler(*args, **kwargs)
    parser = xml.parsers.expat.ParserCreate()
    parser.StartElementHandler = handler.startElement
    parser.EndElementHandler = handler.endElement
    parser.CharacterDataHandler = handler.characters
    if hasattr(xml_input, 'read'):
        parser.ParseFile(xml_input)
    else:
        parser.Parse(xml_input, True)
    return handler.item



# ==========================================
# model.py
# ==========================================

# Author: Adam Grycner (adam_gr [at] gazeta.pl)
#
# Written: 12/11/2011
#
# Released under: GNU GENERAL PUBLIC LICENSE
#
# Ver: 0.4
import os
import threading
import re
import sys


def change_coding(text):
    try:
        if type(text) == str:
          text = text.encode('utf-8')  
        elif sys.platform.startswith('win'):
          text = text.decode('cp1250').encode('utf-8')
    except Exception as e:
        print(e)
    return text

def singleton(cls):
    instances = {}
    def getinstance():
        if cls not in instances:
            instances[cls] = cls()
        return instances[cls]
    return getinstance


#@singleton
class Model(object):
    
    def __init__(self):
        """
        Wczytywanie danych z plikow uploaded.txt i notuploaded.txt
        """
        self.view                  = View()
        self.lock                  = threading.Lock()
        ##synchronizacja zmiany katalogow w chomiku
        self.chdirs_lock           = threading.Lock()
        self.notuploaded_file_name = 'notdownloaded.txt'
        self.uploaded_file_name    = 'downloaded.txt'
        self.uploaded              = []
        self.notuploaded           = []
        
        if not os.path.exists(self.uploaded_file_name):
            open(self.uploaded_file_name, 'w').close()
        f = open(self.uploaded_file_name, 'r')
        self.uploaded = f.read().split('\n')
        self.uploaded = set([i.strip() for i in self.uploaded])
        f.close()
        #TODO: tu stanowczo jakis test zrobic
        if not os.path.exists(self.notuploaded_file_name):
        	open(self.notuploaded_file_name,"w").close()
        f     = open(self.notuploaded_file_name,"r")
        files = [ i.strip() for i in f.readlines()]
        f.close()
        self.notuploaded_resume = []
        self.notuploaded_normal = []
        self.pending            = []
        
        for f in files:
            try:
                filepath, filename, folder_id, chomik_id, token, host, port, stamp = re.findall("([^\t]*)\t([^\t]*)\t([^\t]*)\t([^\t]*)\t([^\t]*)\t([^\t]*)\t([^\t]*)\t([^\t]*)", f)[0]
                self.notuploaded_resume.append( (filepath, filename, folder_id, chomik_id, token, host, port, stamp) )
            except IndexError as e:
                self.notuploaded_normal.append( f.strip() )
        
    
    def _aux_remove_notuploaded_resume(self, filepath):
        filepath = change_coding(filepath)
        it = 0
        while it < len(self.notuploaded_resume):
            i = self.notuploaded_resume[it]
            if i[0] == filepath:
                self.notuploaded_resume.remove(i)
            it += 1
            
    def _aux_remove_notuploaded_normal(self, filepath):
        filepath = change_coding(filepath)
        it = 0
        while it < len(self.notuploaded_normal):
            i = self.notuploaded_normal[it]
            if i == filepath:
                self.notuploaded_normal.remove(i)
            it += 1
            
    def _aux_remove_pending(self, filepath):
        filepath = change_coding(filepath)
        it = 0
        while it < len(self.pending):
            i = self.pending[it]
            if i == filepath:
                self.pending.remove(i)
            it += 1
    
    def add_notuploaded_normal(self, filepath):
        """
        Dodawanie informacji o filepath na liscie notuploaded i w pliku notuploaded.txt
        """
        self.lock.acquire()
        filepath = change_coding(filepath)
        try:
            if not filepath in self.notuploaded_normal:
                self.notuploaded_normal.append(filepath)
                f = open(self.notuploaded_file_name,'a')
                f.write( filepath )
                f.write('\r\n')
                f.close()
        finally:
            self.lock.release()

    def add_notuploaded_resume(self, filepath, filename, folder_id, chomik_id, token, host, port, stamp):
        """
        Dodawanie informacji o filepath i danych do wznawiania na liscie notuploaded i w pliku notuploaded.txt
        """
        self.lock.acquire()
        filepath = change_coding(filepath)
        try:
            #FIXME:danger
            self._aux_remove_notuploaded_resume(filepath)
            self._aux_remove_notuploaded_normal(filepath)
            self._save_notuploaded()
            self.notuploaded_resume.append( (filepath, filename, folder_id, chomik_id, token, host, port, stamp) )
            f = open(self.notuploaded_file_name,'a')
            f.write(change_coding(filepath) + '\t')
            f.write(change_coding(filename) + '\t')
            f.write(str(folder_id) + '\t')
            f.write(str(chomik_id) + '\t')
            f.write(str(token) + '\t')
            f.write(str(host) + '\t')
            f.write(str(port) + '\t')
            f.write(str(stamp))
            f.write('\r\n')
            f.close()
        finally:
            self.lock.release()
    
    def remove_notuploaded(self, filepath):
        """
        Usuwanie filepath z listy notuploaded i z pliku notuploaded.txt
        """
        self.lock.acquire()
        filepath = change_coding(filepath)
        try:
            #FIXME:danger
            self._aux_remove_notuploaded_resume(filepath)
            self._aux_remove_notuploaded_normal(filepath)
            self._save_notuploaded()
        finally:
            self.lock.release()

    def _save_notuploaded(self):
        """
        Zapisanie do pliku nieudanych wyslan
        """
        f = open(self.notuploaded_file_name,'w')
        for nu in self.notuploaded_resume:
            l = [ str(i) for i in list(nu)]
            f.write( change_coding('\t'.join(l)) )
            f.write( '\r\n' )
        for nu in self.notuploaded_normal:
            f.write( change_coding(nu) )
            f.write( '\r\n' )
        f.close()

        
    def get_notuploaded_resume(self):
        """
        Zwraca liste plikow, ktore mozna wznowic
        """
        return self.notuploaded_resume


    def add_uploaded(self, filepath):
        """
        Dodanie filepath do listy plikow poprawnie wyslanych
        """
        self.lock.acquire()
        filepath = change_coding(filepath)
        try:
            self.uploaded.add(filepath)
            f = open(self.uploaded_file_name,'a')
            f.write(filepath + '\r\n')
            f.close()
        finally:
            self.lock.release()


    def in_uploaded(self, filepath):
        """
        Sprawdzanie, czy plik znajduje sie na liscie plikow wyslanych
        """
        self.lock.acquire()
        filepath = change_coding(filepath)
        try:
            result = filepath in self.uploaded
        finally:
            self.lock.release()
        return result
    
    def add_to_pending(self, filepath):
        pass
    
    def remove_from_pending(self, filepath):
        self.lock.acquire()
        try:
            #FIXME:danger
            self._aux_remove_pending(filepath)
            #self.pending = [i for i in self.pending if i != filepath]
        finally:
            self.lock.release()
        
    def is_uploaded_or_pended_and_add(self, filepath):
        """
        Sprawdza, cyz plik byl juz wyslany lub, czy jest przetwarzany.
        Jesli nie, to dodaje go do listy przetwarzanych
        """
        self.lock.acquire()
        try:
            result1 = filepath in self.uploaded
            result2 = filepath in self.pending
            result  = (result1 or result2)
            if (not result1) and (not result2):
                self.pending.append(filepath)
        finally:
            self.lock.release()
        return result
    
    def return_chdirlock(self):
        return self.chdirs_lock
    


# ==========================================
# view.py
# ==========================================

# Author: Adam  (adam_gr [at] gazeta.pl)
#
# Written: 12/11/2011
#
# Released under: GNU GENERAL PUBLIC LICENSE
#
# Ver: 0.4

import ctypes
import sys
import threading
import time, math   



    

###############################################################################################################
if sys.platform.startswith('win'):
    SHORT    = ctypes.c_short
    WORD     = ctypes.c_ushort
    STD_OUTPUT_HANDLE = -11
    
    class COORD(ctypes.Structure):
        _fields_ = [('X', SHORT),('Y', SHORT)]
        
    class SMALL_RECT(ctypes.Structure):
        _fields_ = [("Left", ctypes.c_short), ("Top",ctypes.c_short), ("Right", ctypes.c_short), ("Bottom", ctypes.c_short)]

    class CONSOLE_SCREEN_BUFFER_INFO(ctypes.Structure):
        _fields_ = [("Size", COORD), ("CursorPosition", COORD), ("Attributes", ctypes.c_short), ("Window", SMALL_RECT), ("MaximumWindowSize", COORD)]

    class CONSOLE_CURSOR_INFO(ctypes.Structure):
        _fields_ = [('dwSize',ctypes.c_ulong), ('bVisible', ctypes.c_int)]

    hconsole = ctypes.windll.kernel32.GetStdHandle(-11)
    sbinfo   = CONSOLE_SCREEN_BUFFER_INFO()
    csinfo   = CONSOLE_CURSOR_INFO()
    to_int   = lambda number, default: number and int(number) or default
    

            
    class ConsoleWin(object):
        def __init__(self):
            self.hconsole      = ctypes.windll.kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
            self.orig_sbinfo   = CONSOLE_SCREEN_BUFFER_INFO()
            self.orig_csinfo   = CONSOLE_CURSOR_INFO()
            ctypes.windll.kernel32.GetConsoleScreenBufferInfo(self.hconsole, ctypes.byref(self.orig_sbinfo))
            ctypes.windll.kernel32.GetConsoleCursorInfo(hconsole, ctypes.byref(self.orig_csinfo))
            
        def screen_buffer_info(self):
            sbinfo = CONSOLE_SCREEN_BUFFER_INFO()
            ctypes.windll.kernel32.GetConsoleScreenBufferInfo(self.hconsole, ctypes.byref(sbinfo))
            return sbinfo
        
        def clear_line(self, param = 2):
            #clearing line
            #param == 1: Clear from begining of line to cursor position
            #param == 2: Clear entire line
            #else: Clear from cursor position to end of line
            mode   = param and int(param) or 0
            sbinfo = self.screen_buffer_info()
            if mode == 1: # Clear from begining of line to cursor position
                line_start = COORD(0, sbinfo.CursorPosition.Y)
                line_length = sbinfo.Size.X
            elif mode == 2: # Clear entire line
                line_start = COORD(sbinfo.CursorPosition.X, sbinfo.CursorPosition.Y)
                line_length = sbinfo.Size.X - sbinfo.CursorPosition.X
            else: # Clear from cursor position to end of line
                line_start = sbinfo.CursorPosition
                line_length = sbinfo.Size.X - sbinfo.CursorPosition.X
            chars_written = ctypes.c_int()
            ctypes.windll.kernel32.FillConsoleOutputCharacterA(self.hconsole, ctypes.c_char(' '), line_length, line_start, ctypes.byref(chars_written))
            ctypes.windll.kernel32.FillConsoleOutputAttribute(self.hconsole, sbinfo.Attributes, line_length, line_start, ctypes.byref(chars_written))
            
        def move_cursor(self, x_offset=0, y_offset=0):
            #moving cursor to specific part of screen
            sbinfo = self.screen_buffer_info()
            new_pos = COORD(
                min(max(0, sbinfo.CursorPosition.X + x_offset), sbinfo.Size.X),
                min(max(0, sbinfo.CursorPosition.Y + y_offset), sbinfo.Size.Y)
            )
            ctypes.windll.kernel32.SetConsoleCursorPosition(self.hconsole, new_pos)
        
        def move_up(self, param):
            #moving up certain (param) number of lines
            self.move_cursor(y_offset = -to_int(param, 1))

        def move_down(self, param):
            #moving down certain (param) number of lines
            self.move_cursor(y_offset = to_int(param, 1))
        
        def prev_line(self):
            #moving to previous line on screen
            sbinfo = self.screen_buffer_info()
            new_pos = COORD(
                min(0, sbinfo.Size.X),
                min(max(0, sbinfo.CursorPosition.Y -1), sbinfo.Size.Y)
            )
            ctypes.windll.kernel32.SetConsoleCursorPosition(self.hconsole, new_pos)
            
        def next_line(self):
            #moving to next line on screen
            sbinfo = self.screen_buffer_info()
            new_pos = COORD(
                min(0, sbinfo.Size.X),
                min(max(0, sbinfo.CursorPosition.Y +1), sbinfo.Size.Y)
            )
            ctypes.windll.kernel32.SetConsoleCursorPosition(self.hconsole, new_pos)
###############################################################################################################            
else:
    #TODO: tutaj moznaby jakas nadklase tych konsol stworzyc
    class ConsoleUnix(object):
        def __init__(self):
            self.ESC = chr(27)
            
        def clear_line(self, param = 2):
            #clearing line
            #param == 1: Clear from begining of line to cursor position
            #param == 2: Clear entire line
            #else: Clear from cursor position to end of line
            mode   = param and int(param) or 0
            if mode == 1: # Clear from begining of line to cursor position
                sys.stdout.write(self.ESC + '[1K')
            elif mode == 2: # Clear entire line
                sys.stdout.write(self.ESC + '[2K')
            else: # Clear from cursor position to end of line
                sys.stdout.write(self.ESC + '[0K')
        
        def move_cursor(self, x_offset=0, y_offset=0):
            #moving cursor to specific part of screen
            if x_offset >= 0:
                sys.stdout.write(self.ESC + '[%dC' % (x_offset) )
            else:
                sys.stdout.write(self.ESC + '[%dD' % (-x_offset) )
            if y_offset >= 0:
                sys.stdout.write(self.ESC + '[%dB' % (y_offset) )    
            else:
                sys.stdout.write(self.ESC + '[%dA' % (-y_offset) )    

        def move_up(self, param):
            #moving up certain (param) number of lines
            sys.stdout.write(self.ESC + '[%dA' % (param) )

        def move_down(self, param):
            #moving down certain (param) number of lines
            sys.stdout.write(self.ESC + '[%dB' % (param) )
            
        def prev_line(self):
            #moving to previous line on screen
            sys.stdout.write(self.ESC + '[1A' )
            sys.stdout.write('\r' )
            
        def next_line(self):
            #moving to next line on screen
            sys.stdout.write(self.ESC + '[1B' )
            sys.stdout.write('\r' )
###############################################################################################################
def change_unit_bytes(value):
    if value < 1024:
        return (value, 'B')
    elif value < 1048576:
        return (value/1024., 'kB')
    elif value < 1024**3:
        return (value/1048576., 'MB')
    else:
        return (value/(1024.**3), 'GB')
    
def change_unit_time(value):
    if value < 60:
        return (value, 's.')
    elif value < 60*60:
        return (value/60., 'min')
    else:
        return (value/3600., 'h.')

class ProgressBar(object):
    def __init__(self, total = 100, rate_refresh = 0.5, count = 0, name = ""):
        """count - starting value"""
        self.name        = name
        # Number of units to process
        self.total       = total
        # Refresh rate in seconds
        self.rate_refresh = rate_refresh
        
        # dane progress bara
        self.meter_ticks    = 20
        self.meter_division = float(self.total) / self.meter_ticks
        ##############################
        self.count        = count
        #count, ktore bedzie wyswietlane na ekranie
        self.count_total  = count
        #predkosc
        self.rate_current       = 0.0
        self.rate_current_total = 0.0
        self.meter_value       = int(self.count / self.meter_division)
        self.meter_value_total = int(self.count / self.meter_division)
        #############################
        #time
        self.last_update = None
        #liczba jednostek od ostatniego odswiezenia predkosci
        self.rate_count   = 0
        #ostatnie odswiezenie
        self.last_refresh = 0
        self.history_len   = 10
        self.history       = [None]*self.history_len
        self.history_index = 0
        self.lock = threading.Lock()


    def update(self, count):
        """
        Update data of progress bar
        """
        #rate_current
        #self.count
        #

        now = time.time()
        # Caclulate rate of progress
        rate = 0.0
        # Add count to Total
        self.count += count
        self.count = min(self.count, self.total)
        if self.last_update == None:
            self.last_update = now

        # Device Total by meter division
        value = int(self.count / self.meter_division)
        if value > self.meter_value:
            self.meter_value = value
        
        self.rate_count   += count
        if now - self.last_update > 0.5: #FIXME
            self.history[self.history_index] = self.rate_count / float(now - self.last_update)
            self.history_index = (self.history_index + 1) % self.history_len
            hist = [i for i in self.history if i != None]
            self.rate_current = sum(hist)/float(len(hist))
            self.rate_count = 0
            self.last_update = now            
            ###MUTEXES
            self.update_to_display()

    
    def update_to_display(self):
        """
        Actualize data to display
        """
        #self.lock.acquire()
        #try:
        self.meter_value_total   = self.meter_value
        self.count_total         = self.count
        self.rate_current_total  = self.rate_current
        #finally:
        #    self.lock.release()

    def get_meter(self, **kw):
        """
        Creating progress bar string
        """
        #self.lock.acquire()
        #try:
        bar = '-' * self.meter_value_total
        pad = ' ' * (self.meter_ticks - self.meter_value_total)
        perc = (float(self.count_total) / self.total) * 100
        rate_current, unit =  change_unit_bytes(self.rate_current_total)
        downloaded, unit_d =  change_unit_bytes(self.count_total)
        total, unit_t      =  change_unit_bytes(self.total)
        if self.rate_current_total == 0:
            rest_time      = float("inf")
            unit_time      = ''
        else:    
            rest_time, unit_time = change_unit_time( (self.total - self.count_total)/float(self.rate_current_total) )
        
        #finally:
        #    self.lock.release()
        return '[%s>%s] %d%%  %.1f%s/sec  %.1f%s/%.1f%s  %.1f%s' % (bar, pad, perc, rate_current, unit, downloaded, unit_d, total, unit_t, rest_time, unit_time)

###############################################################################################################
def create_console():
    """Creating console object depending on operating system"""
    if sys.platform.startswith('win'):
        return ConsoleWin()
    else:
        return ConsoleUnix()    

def change_print_coding(text):
    if sys.platform.startswith('win'):
        try:
            text = text.decode('utf-8')
        except Exception:
            try:
                text = text.decode('cp1250')
            except Exception as e:
                pass
    return text

def singleton(cls):
    instances = {}
    def getinstance():
        if cls not in instances:
            instances[cls] = cls()
        return instances[cls]
    return getinstance


#@singleton
class View(object):
    """
    View object (displaying informations)
    """
    def __init__(self):
        self.lock          = threading.Lock()
        self.progress_bars = []
        self.console       = create_console()
        self.last_update   = time.time()
    
    def print_(self, *args):
        """
        Print something on screen
        """
        self.lock.acquire()
        try:
            self.last_update   = time.time()
            self._wipe_progress_bars()
            for i in args: print(change_print_coding(i), end=' ')
            print()
            self._show_progress_bars()
            sys.stdout.flush()
        finally:
            self.lock.release()
    
    def _wipe_progress_bars(self):
        """
        Remove progress bar objects from screen
        """
        for progress_bar in self.progress_bars:
            #TODO: kodowanie
            self.console.prev_line()
            self.console.clear_line(2)
            self.console.prev_line()
            self.console.clear_line(2)
        sys.stdout.flush()
    

    def _show_progress_bars(self):
        """
        Show progress bar objects on screen
        """
        for progress_bar in self.progress_bars:
            #TODO: kodowanie
            #sys.stdout.write( change_print_coding(progress_bar.name) )
            print(change_print_coding(progress_bar.name[-80:]), end=' ')
            sys.stdout.write('\r\n')
            sys.stdout.write(progress_bar.get_meter())
            sys.stdout.write('\r\n')
        sys.stdout.flush()

    
    def update_progress_bars(self):
        """
        Redisplay progress bar objects
        """
        #sprawdzic kiedy ostatnio byl aktualizowany ekran
        self.lock.acquire()
        try:
            now = time.time()
            if now - self.last_update > 0.5:
                self._wipe_progress_bars()
                self._show_progress_bars()
                sys.stdout.flush()
                self.last_update   = time.time()
        finally:
            self.lock.release()

    
    def add_progress_bar(self, progress_bar_object):
        """
        Add progress bar object on list
        """
        self.lock.acquire()
        try:
            #sys.stdout.write( change_print_coding(progress_bar_object.name) )
            print(change_print_coding(progress_bar_object.name), end=' ')
            sys.stdout.write('\r\n')
            sys.stdout.write(progress_bar_object.get_meter())
            sys.stdout.write('\r\n')        
            self.progress_bars.append(progress_bar_object)
        finally:
            self.lock.release()

    
    def delete_progress_bar(self, progress_bar_object):
        """
        Delete progress bar object from list
        """
        self.lock.acquire()
        try:
            #sys.stdout.write( change_print_coding(progress_bar_object.name) )
            self._wipe_progress_bars()
            print(change_print_coding(progress_bar_object.name), end=' ')
            sys.stdout.write('\r\n')
            progress_bar_object.update_to_display()
            sys.stdout.write(progress_bar_object.get_meter())
            sys.stdout.write('\r\n')        
            self.progress_bars.remove(progress_bar_object)
            self._show_progress_bars()
        finally:
            self.lock.release()
        


# ==========================================
# chomikbox.py
# ==========================================

# Author: Adam (adam_gr [at] gazeta.pl)
#
# Written: 05/08/2012
#
# Released under: GNU GENERAL PUBLIC LICENSE
#

import socket
import urllib.request, urllib.error, urllib.parse
import urllib.request, urllib.parse, urllib.error
import hashlib
import re
import sys
import time
import os
import zlib
#import progress
import traceback
##################
from http.cookiejar import CookieJar
                                 
#############################
glob_timeout = 240
#KONFIGURACJA
#login_ip   = "208.43.223.12"
#login_ip   = "main.box.chomikuj.pl"
login_ip   = "box.chomikuj.pl"
#login_port = 8083
login_port = 80
version = "2.0.8.1"
client = "ChomikBox-" + version

def print_dict_in_dict(d, root = ""):
    if "name" in d:
        print(d)
        print(root + "/" + d["name"], d["id"], end=' ')
        if d["passwd"] == "true":
            print(d["password"])
        else:
            print()
        root += "/" + d["name"]
    for k,v in d.items():
        if type(v) == type({}):
            print_dict_in_dict(v, root)
        elif type(v) == type([]):
            for inner_dict in v:
                print_dict_in_dict(inner_dict, root)


def change_coding(text):
    try:
        if sys.platform.startswith('win'):
            text = text.decode('cp1250').encode('utf-8')
    except Exception as e:
        print(e)
    return text

def to_unicode(text):
    if isinstance(text, bytes):
        try:
            if sys.platform.startswith('win'):
                text = text.decode('cp1250', errors='ignore')
            else:
                text = text.decode('utf8', errors='ignore')
        except Exception as e:
            print(e)
    return text

def unescape_name(text):
    text = text.replace("&quot;", '"')
    text = text.replace("&apos;", "'")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&amp;", "&")
    return text

#####################################################################################################
class ChomikException(Exception):
    def __init__(self, filepath, filename, folder_id, chomik_id, token, server, port, stamp, excpt = None):
        Exception.__init__(self)
        self.filepath  = filepath
        self.filename  = filename
        self.folder_id = folder_id
        self.chomik_id = chomik_id
        self.token     = token
        self.server    = server
        self.port      = port
        self.stamp     = stamp
        self.excpt     = excpt
    
    def __str__(self):
        return str(self.excpt)
    
    def get_excpt(self):
    	return self.excpt
    
    def args(self):
        return (self.filepath, self.filename, self.folder_id, self.chomik_id, self.token, self.server, self.port, self.stamp)

#####################################################################################################
#TODO: zmienic cos z kodowaniem
class Chomik(object):
    def __init__(self, view_ = None, model_ = None, debug = False):
        if view_ == None:
            self.view    = View()
        else:
            self.view    = view_
        if model_ == None:
            self.model   = Model()
        else:
            self.model   = model_
        self.debug         = debug
        self.soap          = SOAP()
        ########
        #root folder
        self.folders_dom   = {}
        self.ses_id        = ''
        self.chomik_id     = '0'
        self.folder_id     = '0'
        self.cur_fold      = []
        self.user          = ''
        self.password      = ''
        self.last_login    = 0
        self.cookie        = ''
        self.chomikbox_url = ''
        self.opener        = None


    def send(self, content, l_ip = "box.chomikuj.pl", l_port = 80):
        if l_ip != None:
            login_ip = l_ip
        if l_port != None:
            login_port = l_port
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(glob_timeout)
        sock.connect( (login_ip, login_port) )
        sock.send(content.encode('utf-8'))
        resp = b""
        kRespSize = 2056
        while True:
            tmp = sock.recv(kRespSize)
            resp   += tmp
            if tmp ==  b'' or tmp.endswith(b"\r\n\r\n"):
                break
        sock.close()
        
        # decode response to perform string operations
        resp_str = resp.decode('utf-8', errors='ignore')
        
        if "Set-Cookie: __cfduid=" in resp_str:
            self.cookie = re.findall("Set-Cookie: __cfduid=([^;]*)", resp_str)[0]
        resp_str = resp_str.partition("\r\n\r\n")[2]
        resp_str = re.sub("\r\n\w{1,10}\r\n", "", resp_str)
        _, _, resp_str = resp_str.partition("<")
        resp_str = "<" + resp_str
        resp_str,_,_ = resp_str.rpartition(">")
        resp_str = resp_str + ">"
        return resp_str
                
        
    def login(self, user, password):
        """
        Logowanie sie do chomika
        Zwraca True przy pomyslnym zalogowani, a False wpp
        """
        self.user          = user
        self.password      = password
        if self.relogin() == True:
            self.get_dir_list()
            return True
        else:
            return False

    def relogin(self):
        if self.last_login + 360 > time.time():
            return True
        self.last_login = time.time()
        password = hashlib.md5(self.password.encode('utf-8')).hexdigest()
        xml_dict = [('ROOT',[('name' , self.user), ('passHash', password), ('ver' , '4'), ('client',[('name','chomikbox'),('version',version) ]) ])]
        xml_content = self.soap.soap_dict_to_xml(xml_dict, "Auth").strip()
        xml_len = len(xml_content)
        header  = """POST /services/ChomikBoxService.svc HTTP/1.1\r\n"""
        header += """SOAPAction: http://chomikuj.pl/IChomikBoxService/Auth\r\n"""
        #header += """Content-Encoding: identity\r\n"""
        header += """Content-Type: text/xml;charset=utf-8\r\n"""
        header += """Content-Length: %d\r\n""" % xml_len
        header += """Connection: close\r\n"""
        header += """Accept-Encoding: identity\r\n"""
        header += """Accept-Language: pl-PL,en,*\r\n"""
        header += """User-Agent: Mozilla/5.0\r\n"""
        header += """Host: box.chomikuj.pl\r\n\r\n"""
        header += xml_content
        resp = self.send(header)
        resp_dict =  self.soap.soap_xml_to_dict(resp)
        status = resp_dict['s:Envelope']['s:Body']['AuthResponse']['AuthResult']['a:status']
        if status != 'Ok':
            self.view.print_( "Blad(relogin):" )
            self.view.print_( status )
            return False
        try:
            chomik_id = resp_dict['s:Envelope']['s:Body']['AuthResponse']['AuthResult']['a:hamsterId']
            ses_id    = resp_dict['s:Envelope']['s:Body']['AuthResponse']['AuthResult']['a:token'] 
            self.ses_id    = ses_id
            self.chomik_id = chomik_id
            if self.ses_id == "-1" or self.chomik_id == "-1":
                return False
        except IndexError as e:
            self.view.print_( "Blad(relogin):" )
            self.view.print_( e )
            self.view.print_( resp )
            return False
        else:
            #self.get_dir_list()
            self.check_events()
            self.log_www()
            return True
    
    def log_www(self):
        if self.opener == None:
            cj = CookieJar()
            self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        self.opener.addheaders.append(('User-Agent','Mozilla/4.0 (compatible; MSIE 5.5; Windows NT)'))
        self.opener.addheaders.append(('X-Requested-With', 'XMLHttpRequest'))
        self.opener.addheaders.append(('Content-Type', 'application/x-www-form-urlencoded; charset=UTF-8'))
        resp = self.opener.open("http://chomikuj.pl/chomik/chomikbox/LoginFromBox?t=" + self.ses_id + "&returnUrl=/ChomikBox")
        cont = resp.read().decode('utf-8')
        resp.close()
        req_token = re.findall("""input name="__RequestVerificationToken".*?value="([^"]*)" """, cont)[0]
        #################
        values = { "ReturnUrl" : "", "Login": self.user, "rememberLogin" : "true" , "Password" : self.password , "__RequestVerificationToken" : req_token }
        data = urllib.parse.urlencode(values).encode('utf-8')
        resp = self.opener.open("http://chomikuj.pl/action/Login/TopBarLogin", data)
        cont = resp.read().decode('utf-8')
        resp.close()
        ########
        values = { "chomikName" : self.user, "folderId": 0, "__RequestVerificationToken" : req_token }
        data = urllib.parse.urlencode(values).encode('utf-8')
        resp = self.opener.open("http://chomikuj.pl/action/chomikbox/DownloadFolderChomikBox", data)
        cont = resp.read().decode('utf-8')
        resp.close()
        match = re.search(r'chomik://files/(\d*)/', cont)
        if match:
            self.chomikbox_url = match.group(1)
        else:
            match_old = re.search(r'chomik://files/:(\d*)/', cont)
            if match_old:
                self.chomikbox_url = match_old.group(1)
            else:
                self.view.print_("Blad wyodrebniania adresu URL z odpowiedzi chomikboxa")
                self.chomikbox_url = "0"


    def get_dir_list(self):
        """
        Pobiera liste folderow chomika.
        """
        self.relogin()
        xml_dict = [('ROOT',[('token' , self.ses_id), ('hamsterId', self.chomik_id), ('folderId' , '0'), ('depth' , 0) ])]
        xml_content = self.soap.soap_dict_to_xml(xml_dict, "Folders").strip()
        xml_len = len(xml_content)
        header  = """POST /services/ChomikBoxService.svc HTTP/1.1\r\n"""
        header += """SOAPAction: http://chomikuj.pl/IChomikBoxService/Folders\r\n"""
        header += """Content-Type: text/xml;charset=utf-8\r\n"""
        if self.cookie != '':
            header += """Cookie: __cfduid={0}\r\n""".format(self.cookie)
        header += """Content-Length: %d\r\n""" % xml_len
        header += """Connection: close\r\n"""
        header += """Accept-Language: pl-PL,en,*\r\n"""
        header += """User-Agent: Mozilla/5.0\r\n"""
        header += """Host: box.chomikuj.pl\r\n\r\n"""
        header += xml_content
        resp = self.send(header)
        resp_dict =  self.soap.soap_xml_to_dict(resp)
        status = resp_dict['s:Envelope']['s:Body']['FoldersResponse']['FoldersResult']['a:status']
        if status != 'Ok':
            self.view.print_( "Blad(pobieranie listy folderow):" )
            self.view.print_( status )        
            return False
        self.folders_dom = resp_dict['s:Envelope']['s:Body']['FoldersResponse']['FoldersResult']['a:folder']
        return True


    def check_events(self):
        """
        Sprawdza ostatni stan aplikacji chomikbox
        """
        self.relogin()
        xml_dict = [('ROOT',[('token' , self.ses_id), ('stats', [("isUploading", '0'), ("isDownloading", '0'),  ("panelSelectedTab", '0'), ("animation", '2') ]) ])]
        xml_content = self.soap.soap_dict_to_xml(xml_dict, "CheckEvents").strip()
        xml_len = len(xml_content)
        header  = """POST /services/ChomikBoxService.svc HTTP/1.1\r\n"""
        header += """SOAPAction: http://chomikuj.pl/IChomikBoxService/CheckEvents\r\n"""
        header += """Content-Type: text/xml;charset=utf-8\r\n"""
        if self.cookie != '':
            header += """Cookie: __cfduid={0}\r\n""".format(self.cookie)
        header += """Content-Length: %d\r\n""" % xml_len
        header += """Connection: close\r\n"""
        header += """Accept-Language: pl-PL,en,*\r\n"""
        header += """User-Agent: Mozilla/5.0\r\n"""
        header += """Host: box.chomikuj.pl\r\n\r\n"""
        header += xml_content
        resp = self.send(header)
        resp_dict =  self.soap.soap_xml_to_dict(resp)
        status = resp_dict['s:Envelope']['s:Body']['CheckEventsResponse']['CheckEventsResult']['status']['#text']
        if status != 'Ok':
            self.view.print_( "Blad(sprawdzanie stanu chomikboxa):" )
            self.view.print_( status )
            return False
        return True


    def cur_adr(self, atr = None):
        """
        Zwracanie lub ustawianie obecnego polozenia w katalogach
        """
        if atr == None:
            return self.cur_fold, self.folder_id
        else:
            self.cur_fold, self.folder_id = atr

    
    def get_next_folder(self, folders_dom = None, root = ""):
        if folders_dom == None:
            folders_dom = self.folders_dom
        if "name" in folders_dom:
            yield (folders_dom["id"], root + "/" + folders_dom["name"])
            root += "/" + folders_dom["name"]
        for k,v in folders_dom.items():
            if type(v) == type({}):
                for i in self.get_next_folder(v, root):
                    yield i
            elif type(v) == type([]):
                for inner_dict in v:
                    for i in self.get_next_folder(inner_dict, root):
                        yield i
                        
    def chdirs(self, directories):
        folders = [i.replace("/","") for i in directories.split('/') if i != '']
        result = self.__access_node(folders, self.folders_dom)
        if result == None:
            self.view.print_("Bledna sciezka", directories)
        return result
    
    def __access_node(self, directories, folders_dom):
        if len(directories) == 0:
            return folders_dom
        folders_dom = folders_dom['folders']['FolderInfo']
        #TODO - utf
        if "name" in folders_dom and folders_dom['name'] == unescape_name(to_unicode(directories[0])):
            return self.__access_node(directories[1:], folders_dom)
        if type(folders_dom) == type([]):
            for inner_dict in folders_dom:
                if "name" in inner_dict and inner_dict['name'] == unescape_name(to_unicode(directories[0])):
                    return self.__access_node(directories[1:], inner_dict)
        return None
            
            
        

                        
    def get_files_list(self, folder_id):
        #TODO: nie wiem jaki ma byc stamp
        stamp = 0
        #reqid =  str(self.chomik_id) + "/" + str(folder_id)
        reqid =  str(self.chomikbox_url) + "/" + str(folder_id)
        #reqid?
        xml_dict = [('ROOT', [('token', self.ses_id), ( 'sequence', [('stamp', stamp), ('part', 0), ('count', 1), ]), ('disposition', 'download'), ('list', [('DownloadReqEntry', [('id', reqid), ('agreementInfo', [('AgreementInfo',[('name', 'own')])])] )]) ] ) ]
        #xml_dict = [('ROOT', [('token', self.ses_id), ( 'sequence', [('stamp', stamp), ('part', 0), ('count', 1), ]), ('disposition', 'download'), ('list', [('DownloadReqEntry', [('id', reqid)] )]) ] ) ]
        xml_content = self.soap.soap_dict_to_xml(xml_dict, "Download").strip()
        xml_len = len(xml_content)
        header  = """POST /services/ChomikBoxService.svc HTTP/1.1\r\n"""
        header += """SOAPAction: http://chomikuj.pl/IChomikBoxService/Download\r\n"""
        header += """Content-Type: text/xml;charset=utf-8\r\n"""
        if self.cookie != '':
            header += """Cookie: __cfduid={0}\r\n""".format(self.cookie)
        header += """Content-Length: %d\r\n""" % xml_len
        header += """Connection: close\r\n"""
        header += """Accept-Encoding: identity\r\n"""
        header += """Accept-Language: pl-PL,en,*\r\n"""
        header += """User-Agent: Mozilla/5.0\r\n"""
        header += """Host: box.chomikuj.pl\r\n\r\n"""
        header += xml_content
        resp = self.send(header)
        resp_dict =  self.soap.soap_xml_to_dict(resp)
        status = resp_dict['s:Envelope']['s:Body']['DownloadResponse']['DownloadResult']['a:status']
        if status != 'Ok':
            self.view.print_( "Blad(pobieranie listy plikow z folderu %s):" % str(folder_id) )
            self.view.print_( status )        
            return False
        file_list = resp_dict['s:Envelope']['s:Body']['DownloadResponse']['DownloadResult']['a:list']['DownloadFolder']['files']
        result = [i for i in self.__get_files_list_aux(file_list)]
        return result

            
    def __get_files_list_aux(self, files_dict):
        if files_dict == None or files_dict == "None":
            pass
        else:
            files_list = files_dict["FileEntry"]
            if type(files_list) == type({}) and type(files_list["url"]) != type({}):
                yield (files_list["name"], files_list["url"])
            elif type(files_list) == type([]):
                for inner_dict in files_list :
                    if type(inner_dict["url"]) != type({}):
                        yield (inner_dict["name"], inner_dict["url"])
        

    def download_token(self):
        reqid = 353442452
        stamp = 2
        xml_dict = [('ROOT', [('token', self.ses_id), ( 'sequence', [('stamp', stamp), ('part', 0), ('count', 1), ]), ('disposition', 'download'), ('list', [('DownloadReqEntry', [('id', reqid), ('agreementInfo', [('AgreementInfo',[('name', 'own')])])] )]) ] ) ]
        xml_dict = [('ROOT', [('token', self.ses_id), ( 'sequence', [('stamp', stamp), ('part', 0), ('count', 1), ]), ('disposition', 'player.audio'), ('list', [('DownloadReqEntry', [('id', reqid), ('agreementInfo', [('AgreementInfo',[('name', 'access')])])] )]) ] ) ]
        #reqid = "20188/1616"
        #xml_dict = [('ROOT', [('token', self.ses_id), ( 'sequence', [('stamp', stamp), ('part', 0), ('count', 1), ]), ('disposition', 'download'), ('list', [('DownloadReqEntry', [('id', reqid)] )]) ] ) ]
        xml_content = self.soap.soap_dict_to_xml(xml_dict, "Download").strip()
        xml_len = len(xml_content)
        header  = """POST /services/ChomikBoxService.svc HTTP/1.1\r\n"""
        header += """SOAPAction: http://chomikuj.pl/IChomikBoxService/Download\r\n"""
        header += """Content-Type: text/xml;charset=utf-8\r\n"""
        header += """Content-Length: %d\r\n""" % xml_len
        header += """Connection: close\r\n"""
        header += """Accept-Language: pl-PL,en,*\r\n"""
        header += """User-Agent: Mozilla/5.0\r\n"""
        header += """Host: box.chomikuj.pl\r\n\r\n"""
        header += xml_content
        resp = self.send(header)
        #print resp
        resp_dict =  self.soap.soap_xml_to_dict(resp)
        #print resp_dict

        
        
        


# ==========================================
# downloader.py
# ==========================================

'''
Created on 15-08-2012

@author: adam
'''
import getpass
import re
import traceback
import sys
import os
import threading
import urllib.request, urllib.parse, urllib.error
import urllib.request, urllib.error, urllib.parse
import time

class ReportHook(object):
    def __init__(self, rate_refresh, name, view):
        self.initiatlized = False
        self.rate_refresh = rate_refresh
        self.name         = name
        self.view         = view
    
    def update(self, count, block_size, total):
        if not self.initiatlized:
            self.initiatlized = True
            self.pb = ProgressBar(total=total, rate_refresh = self.rate_refresh, count = 0, name = self.name)
            self.view.add_progress_bar(self.pb)
        else:
            self.pb.update(block_size)
            self.view.update_progress_bars()
    
    def remove_pb(self):
        if self.initiatlized:
            self.view.update_progress_bars()
            self.view.delete_progress_bar(self.pb)
            
            

class DownloaderThread(threading.Thread):
    def __init__(self, pool_sema, filepath, chomik_file_path, url, view_, model_):
        threading.Thread.__init__(self)
        self.pool_sema  = pool_sema
        self.filepath   = filepath
        self.chomik_file_path = chomik_file_path
        self.view       = view_
        self.model      = model_
        self.url        = url
        self.daemon     = True
    
    def run(self):
        self.model.add_notuploaded_normal(self.chomik_file_path)
        self.view.print_("Pobieranie:", self.filepath, '\r\n')
        pb = ReportHook(0.5, self.filepath, self.view)
        try:
            opener = urllib.request.FancyURLopener({}) 
            opener.retrieve(self.url, self.filepath, pb.update )
        except Exception as e:
            self.view.print_("Blad:", e)
            self.view.print_(self.filepath)
            pb.remove_pb()
            self.pool_sema.release()
        else:
            self.model.remove_notuploaded(self.chomik_file_path)
            self.model.add_uploaded(self.chomik_file_path)
            pb.remove_pb()
            self.view.print_("Pobrano:", self.filepath, '\r\n')
            self.pool_sema.release()   
        
 
    
                
class Downloader(object):
    def __init__(self, user = None, password = None, view_ = None, model_ = None, debug = False, threads = 1):
        if view_ == None:
            self.view    = View()
        else:
            self.view    = view_
        if model_ == None:
            self.model   = Model()
        else:
            self.model   = model_
        self.debug            = debug
        self.user             = user
        self.password         = password
        maxthreads            = threads
        self.pool_sema         = threading.BoundedSemaphore(value=maxthreads)
        self.chomik = Chomik(self.view, self.model)
        if self.user == None:
            self.user     = input('Podaj nazwe uzytkownika:\n')
        if self.password == None:
            self.password = getpass.getpass('Podaj haslo:\r\n')
        self.view.print_('Logowanie')
        if not self.chomik.login(self.user, self.password):
            self.view.print_( 'Bledny login lub haslo' )
            sys.exit(1)
    
    def download_folder(self, chomik_folder_path, disc_folder_path):
        folder_dom =  self.chomik.chdirs(chomik_folder_path)
        if folder_dom == None:
            return
        chomik_folder_path = [self.user] + [i for i in chomik_folder_path.split("/") if i != ""]
        chomik_folder_path = "/" + "/".join(chomik_folder_path[:-1]) + "/"
        for folder_id, chomik_folder in self.chomik.get_next_folder(folders_dom=folder_dom):
            folder_path      = os.path.join(disc_folder_path, chomik_folder[1:255])
            chomik_path      = chomik_folder_path + chomik_folder
            chomik_path      = chomik_path.replace("//","/")
            if not os.path.exists( folder_path ):
                os.makedirs( folder_path  )
            
            # Start gathering threads for this folder
            threads = self.__download_files_in_folder(folder_id, folder_path, chomik_path)
            for t in threads:
                t.join()

    def __download_files_in_folder(self, folder_id, folder_path, chomik_path):
        threads = []
        for name, url in self.chomik.get_files_list(folder_id):
            filepath         = os.path.join(folder_path, name) 
            chomik_file_path = os.path.join(chomik_path, name)
            if self.model.in_uploaded(chomik_file_path):
                continue
            self.pool_sema.acquire()
            t = DownloaderThread(self.pool_sema, filepath, chomik_file_path, url, self.view, self.model)
            t.start()
            threads.append(t)
        return threads
                
                


# ==========================================
# main.py
# ==========================================

'''
Created on 25-08-2012

@author: adam
'''
import sys
import getopt

def usage():
    print('Użycie programu:')
    print('python', sys.argv[0], '[-h|--help] [-t|--threads]  [-l|--login nazwa_chomika] [-p|--password haslo chomika] "katalog_na_chomikuj" "katalog_lokalny"\n')
    print('-h,--help\t\t pokazuje pomoc programu')
    print('-l,--login\t\t login/nazwa_uzytkownika do chomika')
    print('-p,--password\t\t haslo do chomika. Przyklad:', end=' ')
    print('python', sys.argv[0], '-l nazwa_chomika -p haslo "/katalog1/katalog2/katalog3" "/home/nick/Dokumenty/"')
    print('-t, --threads\t\t liczba watkow (ile plikow jest jednoczescnie wysylanych). Przyklad: ', end=' ')
    print('python', sys.argv[0], '-t 5 "/katalog1/katalog2/katalog3" "/home/nick/Dokumenty"')

    
def start():
    try:
        opts, args = getopt.getopt(sys.argv[1:], 'hl:p:t:d', ['help','login', 'password','threads', 'debug'])
    except Exception as e:
        print('Przekazano niepoprawny parametr')
        print(e)
        usage()
        sys.exit(2)
    
    if len(args) != 2:
        usage()
        sys.exit()
    
    login    = None
    password = None
    threads  = 1
    debug    = False
    for opt, arg in opts:
        if opt in ('-h', '--help'):
            usage()
            sys.exit()
        elif opt in ('-l', '--login'):
            login = arg
        elif opt in ('-p', '--password'):
            password = arg
        elif opt in ('-t', '--threads'):
            threads = int(arg)
        elif opt in ('-d', '--debug'):
            debug = True
    d = Downloader(login, password,  debug = debug, threads = threads)
    d.download_folder(args[0], args[1])

if __name__ == '__main__':
    start()
