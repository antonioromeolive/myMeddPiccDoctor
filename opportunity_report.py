# ------------------------------------------------------------------------------
# File:          opportunity_report.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import json
from datetime import datetime
import os
from typing import Dict, List, Any, Optional, Union
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (SimpleDocTemplate, Paragraph as _RL_Paragraph,
                                 Spacer, PageBreak, Table, TableStyle, Image,
                                 KeepTogether)
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.graphics.shapes import Drawing, Circle, Wedge, String, Rect
from xml.sax.saxutils import escape
import rom_const as rc

# --- CJK (Japanese) glyph support -----------------------------------------
# Standard ReportLab Type1 fonts (Helvetica/Times/Courier) have no glyphs for
# Japanese characters, so any CJK codepoint renders as a "tofu" box. We lazily
# register HeiseiKakuGo-W5 (a CIDFont that ships with ReportLab — no .ttf
# needed) and wrap contiguous CJK runs in a <font name="..."> tag inside
# Paragraph markup. Latin text continues to render in its original font.
CJK_FONT_NAME = 'HeiseiKakuGo-W5'
_CJK_FONT_REGISTERED = False
_CJK_RE = re.compile(
    r'[　-〿぀-ゟ゠-ヿ'
    r'㐀-䶿一-鿿＀-￯]+'
)
_CJK_CHAR_RE = re.compile(
    r'[　-〿぀-ゟ゠-ヿ'
    r'㐀-䶿一-鿿＀-￯]'
)


def _ensure_cjk_font():
    """Register the built-in CJK CIDFont once, on first need."""
    global _CJK_FONT_REGISTERED
    if _CJK_FONT_REGISTERED:
        return True
    try:
        pdfmetrics.registerFont(UnicodeCIDFont(CJK_FONT_NAME))
        _CJK_FONT_REGISTERED = True
    except Exception:
        _CJK_FONT_REGISTERED = False
    return _CJK_FONT_REGISTERED


def wrap_cjk(text):
    """Wrap contiguous CJK runs in a font tag for ReportLab miniHTML.

    Safe to call on strings that already contain markup: characters inside
    <...> tags are passed through untouched. Returns the input unchanged when
    no CJK is present or when font registration fails.
    """
    if not text:
        return text
    s = str(text)
    if not _CJK_RE.search(s):
        return s
    if not _ensure_cjk_font():
        return s

    out = []
    i = 0
    n = len(s)
    in_tag = False
    while i < n:
        ch = s[i]
        if ch == '<':
            in_tag = True
            out.append(ch)
            i += 1
            continue
        if ch == '>':
            in_tag = False
            out.append(ch)
            i += 1
            continue
        if in_tag:
            out.append(ch)
            i += 1
            continue
        m = _CJK_RE.match(s, i)
        if m:
            out.append(f'<font name="{CJK_FONT_NAME}">{m.group(0)}</font>')
            i = m.end()
        else:
            out.append(ch)
            i += 1
    return ''.join(out)


def Paragraph(text, *args, **kwargs):
    """Drop-in Paragraph that auto-wraps CJK runs in a CJK-capable font."""
    if isinstance(text, str):
        text = wrap_cjk(text)
    return _RL_Paragraph(text, *args, **kwargs)
# --------------------------------------------------------------------------

def emphasize_working_phrases(text):
    """
    Makes 'POSITIVE' and 'TO REVIEW' bold
    inside a string for use in a ReportLab Paragraph.
    """
    if not text:
        return ""

    s = str(text)
    s = escape(s)  # Escape &, <, > so they don't break XML parsing

    # Important: replace the longer phrase first to avoid overlapping replacements
    s = re.sub(r"TO_REVIEW", r"<b>TO REVIEW</b>", s)
    s = re.sub(r"POSITIVE", r"<b>POSITIVE</b>", s)

    return s

class ReportConfig:
    """Configuration class for controlling report generation."""
    
    def __init__(self):
        # Main sections control
        self.sections = {
            'cover_page': True,
            'executive_summary': True,
            'meddpicc_analysis': True,
            'three_whys': True,
            'close_plan': True,  # New section, enabled by default
            'data_quality': True,
            'appendix': True
        }
        
        # Component-level controls for MEDDPICC cards
        self.meddpicc_components = {
            'comments': True,
            'areas_to_improve': True,
            'examples': True,
            'qa_assessment': True,
            'score_visualization': True,
            'original_text': True
        }
        
        # Executive summary components
        self.executive_components = {
            'overall_assessment': True,
            'close_plan_assessment': True,
            'metrics_table': True,
            'gauge': True,
            'probability_section': True  # New component for probability data
        }
        
        # Style preferences
        self.style_options = {
            'example_style': 'inline',  # 'inline', 'separate', 'hidden'
            'score_bar_style': 'horizontal',  # 'horizontal', 'circular', 'both'
            'color_scheme': 'default'  # could be extended for themes
        }
        
        # Report metadata
        self.show_footer = True
        self.show_page_numbers = True
        self.show_logos = True


class NumberedCanvas(canvas.Canvas):
    """Custom canvas for adding page numbers and footers."""
    
    def __init__(self, *args, **kwargs):
        self.config = kwargs.pop('config', ReportConfig())
        self.logo1_path = kwargs.pop('logo1_path', None)
        self.logo2_path = kwargs.pop('logo2_path', None)
        self.account_name = kwargs.pop('account_name', '')
        self.opportunity_name = kwargs.pop('opportunity_name', '')
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self.config.show_footer:
                self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        page_num = self._pageNumber
        
        # Skip footer on first page (cover page)
        if page_num == 1:
            return
        
        # Draw footer line
        self.setStrokeColor(colors.HexColor('#667eea'))
        self.setLineWidth(1)
        self.line(0.75*inch, 0.5*inch, letter[0] - 0.75*inch, 0.5*inch)
        
        # Left: Logo 1
        if self.config.show_logos and self.logo1_path and os.path.exists(self.logo1_path):
            try:
                self.drawImage(self.logo1_path, 0.75*inch, 0.15*inch, 
                              width=0.8*inch, height=0.3*inch, 
                              preserveAspectRatio=True, mask='auto')
            except:
                pass
        
        # Center: Account and Opportunity names (truncated to fit between logos)
        if self.account_name and self.opportunity_name:
            self.setFillColor(colors.HexColor('#666666'))

            latin_font = 'Helvetica'
            size = 9
            cjk_font = CJK_FONT_NAME if _ensure_cjk_font() else latin_font

            def font_for(ch: str) -> str:
                return cjk_font if _CJK_CHAR_RE.match(ch) else latin_font

            def mixed_width(text: str) -> float:
                # Sum widths run-by-run so CJK characters use the CJK font's
                # metrics instead of being measured as missing Helvetica glyphs.
                if not text:
                    return 0.0
                total = 0.0
                run = []
                run_font = None
                for ch in text:
                    f = font_for(ch)
                    if run_font is None:
                        run_font = f
                        run.append(ch)
                    elif f == run_font:
                        run.append(ch)
                    else:
                        total += self.stringWidth(''.join(run), run_font, size)
                        run = [ch]
                        run_font = f
                if run:
                    total += self.stringWidth(''.join(run), run_font, size)
                return total

            def draw_mixed(x: float, y: float, text: str) -> None:
                run = []
                run_font = None
                for ch in text:
                    f = font_for(ch)
                    if run_font is None:
                        run_font = f
                        run.append(ch)
                    elif f == run_font:
                        run.append(ch)
                    else:
                        s = ''.join(run)
                        self.setFont(run_font, size)
                        self.drawString(x, y, s)
                        x += self.stringWidth(s, run_font, size)
                        run = [ch]
                        run_font = f
                if run:
                    s = ''.join(run)
                    self.setFont(run_font, size)
                    self.drawString(x, y, s)

            # Available horizontal space between the left logo (ends ~1.65") and
            # the right logo (starts at letter[0] - 1.8"), minus a small padding.
            left_bound = 1.65 * inch
            right_bound = letter[0] - 1.9 * inch
            max_width = right_bound - left_bound

            def fit(text: str) -> str:
                if mixed_width(text) <= max_width:
                    return text
                ellipsis = '...'
                ell_w = mixed_width(ellipsis)
                lo, hi = 0, len(text)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if mixed_width(text[:mid]) + ell_w <= max_width:
                        lo = mid
                    else:
                        hi = mid - 1
                return text[:lo].rstrip() + ellipsis if lo > 0 else ''

            center_text = f"{self.account_name} - {self.opportunity_name}"
            if mixed_width(center_text) > max_width:
                sep = ' - '
                sep_w = mixed_width(sep)
                half = (max_width - sep_w) / 2

                def fit_to(text: str, budget: float) -> str:
                    if mixed_width(text) <= budget:
                        return text
                    ellipsis = '...'
                    ell_w = mixed_width(ellipsis)
                    lo, hi = 0, len(text)
                    while lo < hi:
                        mid = (lo + hi + 1) // 2
                        if mixed_width(text[:mid]) + ell_w <= budget:
                            lo = mid
                        else:
                            hi = mid - 1
                    return text[:lo].rstrip() + ellipsis if lo > 0 else ellipsis

                acct = fit_to(self.account_name, half)
                opp = fit_to(self.opportunity_name, half)
                center_text = f"{acct}{sep}{opp}"
                center_text = fit(center_text)

            text_width = mixed_width(center_text)
            draw_mixed((letter[0] - text_width) / 2, 0.25*inch, center_text)
        
        # Right: Logo 2 and Page number
        if self.config.show_logos and self.logo2_path and os.path.exists(self.logo2_path):
            try:
                self.drawImage(self.logo2_path, letter[0] - 1.8*inch, 0.15*inch, 
                              width=0.3*inch, height=0.31*inch, 
                              preserveAspectRatio=True, mask='auto')
            except:
                pass
        
        if self.config.show_page_numbers:
            page_text = f"Page {page_num} of {page_count}"
            self.setFont('Helvetica', 9)
            self.setFillColor(colors.HexColor('#666666'))
            self.drawRightString(letter[0] - 0.75*inch, 0.25*inch, page_text)


class DataNormalizer:
    """Utility class for normalizing and validating data."""
    
    @staticmethod
    def normalize_assessment(assessment: Union[str, Dict]) -> str:
        """Normalize assessment data from various formats."""
        if isinstance(assessment, str):
            return assessment
        elif isinstance(assessment, dict):
            working = escape(assessment.get('positive', '') or '')
            not_working: str = escape(assessment.get('to_review', '') or '')
            parts = []
            if working:
                parts.append(f"<b>Positive:</b> {working}")
            if not_working:
                parts.append(f"<b>To Review:</b> {not_working}")
            return '<br/><br/>'.join(parts) if parts else 'No assessment available.'
        return 'No assessment available.'
    
    @staticmethod
    def safe_get(data: Dict, key: str, default: Any = None) -> Any:
        """Safely get value from dictionary with default."""
        try:
            return data.get(key, default)
        except (AttributeError, TypeError):
            return default
    
    @staticmethod
    def ensure_list(value: Any) -> List:
        """Ensure value is a list."""
        if value is None:
            return []
        if isinstance(value, list):
            return value
        return [value]
    
    @staticmethod
    def ensure_numeric(value: Any, default: float = 0) -> float:
        """Ensure value is numeric."""
        try:
            return float(value)
        except (TypeError, ValueError):
            return default


class VisualizationFactory:
    """Factory class for creating visual elements."""
    
    @staticmethod
    def get_score_color(score: float, max_score: float) -> colors.Color:
        """Get color based on score percentage."""
        try:
            if max_score <= 0:
                return colors.HexColor('#999999')
            percentage = (score / max_score) * 100
            if percentage >= rc.SCORE_THRESHOLD_HIGH:
                return colors.HexColor('#4caf50')  # Green
            elif percentage >= rc.SCORE_THRESHOLD_MID:
                return colors.HexColor('#ff9800')  # Orange
            else:
                return colors.HexColor('#f44336')  # Red
        except (TypeError, ZeroDivisionError):
            return colors.HexColor('#999999')

    @staticmethod
    def create_status_flag(score: float, max_score: float, size: int = 20) -> Drawing:
        """Create a colored circle indicator based on score."""
        drawing = Drawing(size, size)
        color = VisualizationFactory.get_score_color(score, max_score)
        drawing.add(Circle(size/2, size/2, size/2.5, 
                          fillColor=color,
                          strokeColor=colors.white,
                          strokeWidth=2))
        return drawing

    @staticmethod
    def create_gauge(score: float, max_score: float, size: int = 150) -> Drawing:
        """Create a circular gauge chart."""
        drawing = Drawing(size, size)
        
        try:
            percentage = min(100, (score / max_score) * 100) if max_score > 0 else 0
            angle = (percentage / 100) * 360
            gauge_color = VisualizationFactory.get_score_color(score, max_score)
            
            # Background circle
            drawing.add(Circle(size/2, size/2, size/2.5, 
                              fillColor=colors.HexColor('#e0e0e0'),
                              strokeColor=None))
            
            # Score arc
            if angle > 0:
                wedge = Wedge(size/2, size/2, size/2.5, 90-angle, 90,
                             fillColor=gauge_color, strokeColor=None)
                drawing.add(wedge)
            
            # Inner white circle
            drawing.add(Circle(size/2, size/2, size/2.5 - 20,
                              fillColor=colors.white, strokeColor=None))
            
            # Percentage text
            pct_text = String(size/2, size/2 + 5, f"{percentage:.0f}%",
                               fontSize=28, fillColor=colors.HexColor('#1a3c6e'),
                               textAnchor='middle', fontName='Helvetica-Bold')
            drawing.add(pct_text)

            # Score / Max text
            max_text = String(size/2, size/2 - 18, f"{int(score)} / {int(max_score)}",
                             fontSize=12, fillColor=colors.HexColor('#666666'),
                             textAnchor='middle', fontName='Helvetica')
            drawing.add(max_text)
        except Exception:
            # Fallback to gray circle on error
            drawing.add(Circle(size/2, size/2, size/2.5, 
                              fillColor=colors.HexColor('#cccccc'),
                              strokeColor=None))
        
        return drawing

    @staticmethod
    def create_score_bar(score: float, max_score: float, width: int = 100, height: int = 10) -> Drawing:
        """Create a horizontal score bar."""
        drawing = Drawing(width, height + 5)
        
        try:
            # Background bar
            drawing.add(Rect(0, 0, width, height,
                            fillColor=colors.HexColor('#e0e0e0'),
                            strokeColor=None))
            
            # Score bar
            if max_score > 0:
                score_width = min(width, (score / max_score) * width)
                bar_color = VisualizationFactory.get_score_color(score, max_score)
                drawing.add(Rect(0, 0, score_width, height,
                                fillColor=bar_color, strokeColor=None))
        except Exception:
            pass
        
        return drawing


class MEDDPICCReport:
    """Main report generator class."""
    
    def __init__(self, json_data: Union[str, Dict], 
                 output_filename: str = "meddpicc_report.pdf",
                 config: Optional[ReportConfig] = None,
                 logo1_path: Optional[str] = None,
                 logo2_path: Optional[str] = None):
        """
        Initialize the MEDDPICC report generator.
        
        Args:
            json_data: JSON filename, JSON string, or dictionary
            output_filename: Output PDF filename
            config: ReportConfig object for controlling output
            logo1_path: Path to first logo image
            logo2_path: Path to second logo image
        """
        self.config = config or ReportConfig()
        self.data = self._load_data(json_data)
        self.output_filename = output_filename
        self.logo1_path = logo1_path
        self.logo2_path = logo2_path
        
        # Extract metadata
        self.account_name = DataNormalizer.safe_get(self.data, 'account_name', 'N/A')
        self.opportunity_name = DataNormalizer.safe_get(self.data, 'opportunity_name', 'N/A')
        
        # Setup document
        self.doc = SimpleDocTemplate(
            output_filename,
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch
        )
        self.story = []
        self.styles = getSampleStyleSheet()
        self._setup_styles()
        
        # Initialize helper classes
        self.visualizer = VisualizationFactory()
        self.normalizer = DataNormalizer()
    
    def _load_data(self, json_data: Union[str, Dict]) -> Dict:
        """Load and validate JSON data."""
        if isinstance(json_data, str):
            if json_data.endswith('.json'):
                try:
                    with open(json_data, 'r', encoding='utf-8') as f:
                        return json.load(f)
                except FileNotFoundError:
                    raise FileNotFoundError(f"JSON file not found: {json_data}")
                except json.JSONDecodeError as e:
                    raise ValueError(f"Invalid JSON in file {json_data}: {e}")
            else:
                try:
                    return json.loads(json_data)
                except json.JSONDecodeError as e:
                    raise ValueError(f"Invalid JSON string: {e}")
        elif isinstance(json_data, dict):
            return json_data
        else:
            raise TypeError("json_data must be a filename, JSON string, or dictionary")
    
    def _setup_styles(self):
        """Setup custom paragraph styles."""
        # Title styles
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#667eea'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='CustomSubtitle',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#666666'),
            spaceAfter=10,
            alignment=TA_CENTER,
            fontName='Helvetica'
        ))
        
        # Section styles
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=18,
            textColor=colors.HexColor('#667eea'),
            spaceAfter=8,
            spaceBefore=10,
            fontName='Helvetica-Bold'
        ))

        self.styles.add(ParagraphStyle(
            name='CardTitle',
            parent=self.styles['Heading3'],
            fontSize=12,
            textColor=colors.HexColor('#1a1a1a'),
            spaceAfter=6,
            fontName='Helvetica-Bold'
        ))

        # Body styles
        self.styles.add(ParagraphStyle(
            name='CustomBody',
            parent=self.styles['BodyText'],
            fontSize=10,
            textColor=colors.HexColor('#333333'),
            spaceAfter=6,
            alignment=TA_JUSTIFY,
            leading=13
        ))

        self.styles.add(ParagraphStyle(
            name='ImprovementItem',
            parent=self.styles['BodyText'],
            fontSize=9,
            textColor=colors.HexColor('#555555'),
            leftIndent=20,
            spaceAfter=4,
            bulletIndent=10
        ))
        
        self.styles.add(ParagraphStyle(
            name='ExampleText',
            parent=self.styles['BodyText'],
            fontSize=9,
            textColor=colors.HexColor('#667eea'),
            leftIndent=40,
            spaceAfter=3,
            fontName='Helvetica-Oblique'
        ))
        
        self.styles.add(ParagraphStyle(
            name='QAItem',
            parent=self.styles['BodyText'],
            fontSize=9,
            textColor=colors.HexColor('#555555'),
            leftIndent=15,
            spaceAfter=3
        ))
        
        self.styles.add(ParagraphStyle(
            name='AppendixText',
            parent=self.styles['BodyText'],
            fontSize=8,
            textColor=colors.HexColor('#666666'),
            spaceAfter=6,
            alignment=TA_LEFT,
            leading=11,
            fontName='Courier'
        ))

        self.styles.add(ParagraphStyle(
            name='EventCellText',
            parent=self.styles['BodyText'],
            fontSize=7,
            textColor=colors.HexColor('#333333'),
            spaceAfter=0,
            alignment=TA_LEFT,
            leading=9
        ))
    
    def create_cover_page(self):
        """Create the report cover page."""
        if not self.config.sections['cover_page']:
            return
        
        # Logo section
        if self.config.show_logos:
            row = []
            if self.logo1_path and os.path.exists(self.logo1_path):
                try:
                    logo1 = Image(self.logo1_path, width=4*inch, height=1.5*inch)
                    row.append(logo1)
                except:
                    row.append('[LOGO 1 HERE]')
            else:
                row.append('[LOGO 1 HERE]')
            
            logo_table = Table([row], colWidths=[4*inch])
            logo_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            self.story.append(logo_table)
        
        self.story.append(Spacer(1, 1.5*inch))
        
        # Title and subtitle
        title = Paragraph("MEDDPICC<br/>Assessment Report", self.styles['CustomTitle'])
        self.story.append(title)
        
        subtitle = Paragraph(f"{self.account_name} - {self.opportunity_name}",
                           self.styles['CustomSubtitle'])
        self.story.append(subtitle)
        self.story.append(Spacer(1, 0.5*inch))
        
        # Key details table
        overall_score = DataNormalizer.safe_get(self.data, 'overall_score', {})
        total_score = DataNormalizer.safe_get(overall_score, 'total', 0)
        max_score = DataNormalizer.safe_get(overall_score, 'max', 120)
        rating: str = escape(DataNormalizer.safe_get(self.data, 'overall_rating', 'N/A'))
        
        # Get probability data - try both locations
        probability_score_data = DataNormalizer.safe_get(self.data, 'probability_score', {})

        probability = 0
        if not probability_score_data:
            # Fallback to overall_score if probability_score doesn't exist
            probability_score_data = overall_score
            probability = DataNormalizer.safe_get(probability_score_data, 'probability', 0)
        else:
            probability = DataNormalizer.safe_get(probability_score_data, 'probability', 0)
            probability_rational = DataNormalizer.safe_get(probability_score_data, 'probability_rational', '')
            probability_what_will_increase = DataNormalizer.safe_get(probability_score_data, 'what_will_increase_probability', [])

        
        details_data = [
            ['Opportunity Code', DataNormalizer.safe_get(self.data, 'opportunity_code', 'N/A')],
            ['Overall Score', f"{(total_score / max_score * 100):.0f}% ({total_score} / {max_score})" if max_score > 0 else f"{total_score} / {max_score}"],
            ['Closing Probability', f"{int(probability)}%" if probability > 0 else 'N/A'],
            ['Rating', escape(str(rating).upper())],
            ['Report Date', datetime.now().strftime('%B %d, %Y')]
        ]
        
        details_table = Table(details_data, colWidths=[2.5*inch, 3*inch])
        details_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#667eea')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f5f7fa')),
            ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#1a1a1a')),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#667eea')),
        ]))
        self.story.append(details_table)

        # Opportunity recap
        recap_text = DataNormalizer.safe_get(self.data, 'opportunity_recap', '')
        if recap_text:
            self.story.append(Spacer(1, 0.3*inch))
            recap_para = Paragraph(f"<b>Opportunity Recap:</b> {escape(str(recap_text))}", self.styles['Normal'])
            self.story.append(recap_para)

        self.story.append(PageBreak())
    
    def create_executive_summary(self):
        """Create the executive summary page."""
        if not self.config.sections['executive_summary']:
            return
        
        title = Paragraph("Executive Summary", self.styles['SectionHeader'])
        self.story.append(title)
        self.story.append(Spacer(1, 0.15*inch))
        
        # Overall score and assessment
        overall_score = DataNormalizer.safe_get(self.data, 'overall_score', {})
        score = DataNormalizer.ensure_numeric(DataNormalizer.safe_get(overall_score, 'total', 0))
        max_score = DataNormalizer.ensure_numeric(DataNormalizer.safe_get(overall_score, 'max', 120))

        # Show overall score gauge and assessment
        if self.config.executive_components['gauge'] and self.config.executive_components['overall_assessment']:
            gauge = self.visualizer.create_gauge(score, max_score, 150)

            # Overall assessment
            assessment = self.normalizer.normalize_assessment(
                DataNormalizer.safe_get(self.data, 'overall_assessment', 'No assessment available.')
            )
            assessment_para = Paragraph(assessment, self.styles['CustomBody'])
            
            # Rating
            rating: str = escape(DataNormalizer.safe_get(self.data, 'overall_rating', 'N/A'))
            rating_para = Paragraph(f"<b>RATING: {str(rating).upper()}</b>", self.styles['CustomBody'])
            
            summary_data = [[gauge, [rating_para, Spacer(1, 0.1*inch), assessment_para]]]
            summary_table = Table(summary_data, colWidths=[2*inch, 4.5*inch])
            summary_table.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ALIGN', (0, 0), (0, 0), 'CENTER'),
            ]))
            self.story.append(summary_table)
            self.story.append(Spacer(1, 0.15*inch))

        # Probability section (new - right after overall score)
        if self.config.executive_components['probability_section']:
            # Get probability data - try both locations
            probability_score_data = DataNormalizer.safe_get(self.data, 'probability_score', {})
            if probability_score_data:

                probability = DataNormalizer.ensure_numeric(
                    DataNormalizer.safe_get(probability_score_data, 'probability', 0)
                )
                probability_rational = DataNormalizer.safe_get(
                    probability_score_data, 'probability_rational', ''
                )
                what_will_increase_probability = DataNormalizer.ensure_list(
                    DataNormalizer.safe_get(probability_score_data, 'what_will_increase_probability', [])
                )
                
                # Only show if there's probability data
                if probability > 0 or probability_rational or what_will_increase_probability:
                    # Create probability gauge
                    probability_gauge = self.visualizer.create_gauge(probability, 100, 150)
                    
                    # Build right-side content
                    right_side_elements = []
                    
                    # Probability title and rational
                    prob_title = Paragraph(f"<b>Probability of Closing: {int(probability)}%</b>", 
                                        self.styles['CardTitle'])
                    right_side_elements.append(prob_title)
                    
                    if probability_rational:
                        rational_para = Paragraph(escape(str(probability_rational)), self.styles['CustomBody'])
                        right_side_elements.append(Spacer(1, 0.1*inch))
                        right_side_elements.append(rational_para)
                    
                    # Actions to increase probability
                    if what_will_increase_probability:
                        right_side_elements.append(Spacer(1, 0.15*inch))
                        actions_title = Paragraph("<b>Actions to Increase Probability:</b>", 
                                            self.styles['CardTitle'])
                        right_side_elements.append(actions_title)
                        right_side_elements.append(Spacer(1, 0.05*inch))
                        
                        for action in what_will_increase_probability:
                            if action:
                                action_para = Paragraph(f"→ {action}", self.styles['ImprovementItem'])
                                right_side_elements.append(action_para)
                    
                    # Create probability table
                    probability_data = [[probability_gauge, right_side_elements]]
                    probability_table = Table(probability_data, colWidths=[2*inch, 4.5*inch])
                    probability_table.setStyle(TableStyle([
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('ALIGN', (0, 0), (0, 0), 'CENTER'),
                    ]))
                    self.story.append(probability_table)
                    self.story.append(Spacer(1, 0.15*inch))

        # Close Plan Assessment
        if self.config.executive_components['close_plan_assessment']:
            close_plan = self.normalizer.normalize_assessment(
                DataNormalizer.safe_get(self.data, 'close_plan_assessment', '')
            )
            if close_plan and close_plan.strip():
                close_plan_title = Paragraph("<b>Close Plan Assessment:</b>", self.styles['CardTitle'])
                self.story.append(close_plan_title)
                close_plan_para = Paragraph(close_plan, self.styles['CustomBody'])
                self.story.append(close_plan_para)
                self.story.append(Spacer(1, 0.15*inch))

        # Metrics table - commented out as in original
        if self.config.executive_components['metrics_table']:
            percentage = (score / max_score * 100) if max_score > 0 else 0
            meddpicc_items = DataNormalizer.ensure_list(
                DataNormalizer.safe_get(self.data, 'MEDDPICC', [])
            )
            component_count = len(meddpicc_items)
            warnings = DataNormalizer.ensure_list(
                DataNormalizer.safe_get(self.data, 'data_quality_warnings', [])
            )
            warning_count = len(warnings)
            """
            metrics_data = [
                ['Completion Rate', 'Components', 'Warnings'],
                [f'{percentage:.1f}%', str(component_count), str(warning_count)]
            ]
            
            metrics_table = Table(metrics_data, colWidths=[2*inch, 2*inch, 2*inch])
            metrics_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 11),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, 0), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f5f7fa')),
                ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 1), (-1, 1), 18),
                ('TOPPADDING', (0, 1), (-1, 1), 15),
                ('BOTTOMPADDING', (0, 1), (-1, 1), 15),
                ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#667eea')),
            ]))
            self.story.append(metrics_table)
            """
        self.story.append(PageBreak())
    
    @staticmethod
    def _chunk_text(text: str, max_chars: int = 1200) -> List[str]:
        """Split long text into chunks no longer than ``max_chars``.

        Each chunk becomes its own card row so the surrounding table can break
        between pages (a single table row can never split across pages, so an
        over-long Paragraph would otherwise overflow the page frame and crash
        rendering). Splits prefer whitespace boundaries to avoid cutting words.
        """
        text = text.strip()
        if len(text) <= max_chars:
            return [text]

        chunks: List[str] = []
        remaining = text
        while len(remaining) > max_chars:
            # Prefer to break at the last whitespace within the window.
            split_at = remaining.rfind(' ', 0, max_chars)
            if split_at <= 0:
                split_at = max_chars  # no whitespace -> hard cut
            chunks.append(remaining[:split_at].strip())
            remaining = remaining[split_at:].strip()
        if remaining:
            chunks.append(remaining)
        return chunks

    def create_component_card(self, item: Dict) -> Table:
        """Create a card for a MEDDPICC component."""
        card_elements = []
        
        # Extract data
        name = escape(str(DataNormalizer.safe_get(item, 'name', 'N/A')))
        score = DataNormalizer.ensure_numeric(DataNormalizer.safe_get(item, 'score', 0))
        max_score = DataNormalizer.ensure_numeric(DataNormalizer.safe_get(item, 'max', 10))
        
        # Header with visualizations
        if self.config.meddpicc_components['score_visualization']:
            flag = self.visualizer.create_status_flag(score, max_score, 20)
            score_bar = self.visualizer.create_score_bar(score, max_score, 80, 8)
            score_text = f"{int(score)}/{int(max_score)}"
            
            header_data = [[flag, Paragraph(f"<b>{name}</b>", self.styles['CardTitle']),
                           score_bar, Paragraph(score_text, self.styles['CardTitle'])]]
            header_table = Table(header_data, colWidths=[0.4*inch, 3*inch, 1.5*inch, 0.7*inch])
            header_table.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ALIGN', (3, 0), (3, 0), 'RIGHT'),
            ]))
            card_elements.append(header_table)
        else:
            card_elements.append(Paragraph(f"<b>{name}</b> ({int(score)}/{int(max_score)})",
                                          self.styles['CardTitle']))
        
        card_elements.append(Spacer(1, 0.1*inch))
        
        # Comments
        if self.config.meddpicc_components['comments']:
            comments = escape(str(DataNormalizer.safe_get(item, 'comments', 'No comments available.')))
            comments = emphasize_working_phrases(comments)
            if comments and str(comments).strip():
                card_elements.append(Paragraph(str(comments), self.styles['CustomBody']))
                card_elements.append(Spacer(1, 0.1*inch))

        # Original Text (from opportunity source data)
        if self.config.meddpicc_components.get('original_text', False):
            original_text = DataNormalizer.safe_get(item, 'original_text', '')
            if original_text and str(original_text).strip() and str(original_text).strip() != 'N/A':
                card_elements.append(Paragraph("<b>Original Text:</b>", self.styles['CardTitle']))
                # A table row cannot split across pages, so a single very long
                # Paragraph here can exceed a full page frame and crash rendering.
                # Break long source text into multiple paragraphs (one row each)
                # so splitByRow can break the card between pages.
                for chunk in self._chunk_text(str(original_text)):
                    card_elements.append(Paragraph(
                        f"<i><font color='#555555'>{escape(chunk)}</font></i>",
                        self.styles['CustomBody']))
                card_elements.append(Spacer(1, 0.1*inch))

        # QA Assessment
        if self.config.meddpicc_components['qa_assessment']:
            qa_assessment = DataNormalizer.ensure_list(DataNormalizer.safe_get(item, 'qa_assessment', []))
            if qa_assessment:
                manual_score = DataNormalizer.safe_get(item, 'manual_score', {})
                score_text = ""
                if isinstance(manual_score, dict):
                    yes_count = DataNormalizer.safe_get(manual_score, 'yes_count', 0)
                    total = DataNormalizer.safe_get(manual_score, 'total_questions', len(qa_assessment))
                    percentage = DataNormalizer.safe_get(manual_score, 'percentage', 0)
                    score_text = f" <font color='#667eea'>({percentage:.0f}%, {yes_count} of {total})</font>"
                
                card_elements.append(Paragraph(f"<b>Assessment Questions:</b>{score_text}",
                                             self.styles['CardTitle']))
                for qa in qa_assessment:
                    if isinstance(qa, dict):
                        question = escape(str(DataNormalizer.safe_get(qa, 'question', ''))) 
                        answer = escape(str(DataNormalizer.safe_get(qa, 'answer', '')))
                        answer_color = '#4caf50' if str(answer).lower() == 'yes' else '#f44336'
                        card_elements.append(Paragraph(
                            f'<font color="{answer_color}">● </font>{question} <b>({answer})</b>',
                            self.styles['QAItem']))
                card_elements.append(Spacer(1, 0.1*inch))
        
        # Areas to improve with examples
        if self.config.meddpicc_components['areas_to_improve']:
            improvements = DataNormalizer.ensure_list(DataNormalizer.safe_get(item, 'areas_to_improve', []))
            examples = DataNormalizer.ensure_list(DataNormalizer.safe_get(item, 'examples', []))
            
            if improvements:
                card_elements.append(Paragraph("<b>Areas to Improve:</b>", self.styles['CardTitle']))
                
                for i, improvement in enumerate(improvements):
                    if improvement:
                        # Add improvement
                        card_elements.append(Paragraph(f"→ {improvement}", self.styles['ImprovementItem']))
                        
                        # Add example if available and configured
                        if self.config.meddpicc_components['examples'] and i < len(examples) and examples[i]:
                            example_text: str = escape(str(examples[i]))
                            improvement = escape(str(improvement))
                            # Remove "EXAMPLE1:", "EXAMPLE2:" prefix if present
                            """
                            if example_text.startswith('EXAMPLE'):
                                example_text = example_text.split(':', 1)[1].strip() if ':' in example_text else example_text
                            """
                            if self.config.style_options['example_style'] == 'inline':
                                # Inline style - same line as improvement

                                full_text = f"→ {improvement} <i><font color='#667eea'>({example_text})</font></i>"
                                card_elements[-1] = Paragraph(full_text, self.styles['ImprovementItem'])
                            elif self.config.style_options['example_style'] == 'separate':
                                # Separate line for example
                                card_elements.append(Paragraph(f"<i>{example_text}</i>", self.styles['ExampleText']))
        
        # Create table for card - each element in its own row so the table can
        # split across pages when the content is taller than a single page frame.
        card_data = [[elem] for elem in card_elements]
        card_table = Table(card_data, colWidths=[6.5*inch], splitByRow=True)
        card_style = [
            ('BOX', (0, 0), (-1, -1), 2, colors.HexColor('#e0e0e0')),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#ffffff')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            # Padding: left/right on all cells, top only on first, bottom only on last
            ('LEFTPADDING', (0, 0), (-1, -1), 15),
            ('RIGHTPADDING', (0, 0), (-1, -1), 15),
            ('TOPPADDING', (0, 0), (0, 0), 15),
            ('BOTTOMPADDING', (0, -1), (-1, -1), 15),
            # Minimal vertical padding on inner rows to preserve original spacing
            ('TOPPADDING', (0, 1), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -2), 0),
        ]
        card_table.setStyle(TableStyle(card_style))
        
        return card_table
    
    def create_meddpicc_section(self):
        """Create the MEDDPICC analysis section."""
        if not self.config.sections['meddpicc_analysis']:
            return
        
        title = Paragraph("MEDDPICC Analysis", self.styles['SectionHeader'])
        self.story.append(title)
        self.story.append(Spacer(1, 0.12*inch))
        
        meddpicc_items = DataNormalizer.ensure_list(
            DataNormalizer.safe_get(self.data, 'MEDDPICC', [])
        )
        
        if not meddpicc_items:
            self.story.append(Paragraph("No MEDDPICC data available.", self.styles['CustomBody']))
            self.story.append(PageBreak())
            return
        
        for item in meddpicc_items:
            if isinstance(item, dict):
                card = self.create_component_card(item)
                # Append directly (no KeepTogether): the card table uses
                # splitByRow=True so it can break across pages when its content
                # is taller than a single page frame.
                self.story.append(card)
                self.story.append(Spacer(1, 0.12*inch))
        
        self.story.append(PageBreak())
    
    def create_whys_section(self):
        """Create the 3 WHYs section."""
        if not self.config.sections['three_whys']:
            return
        
        title = Paragraph("The 3 WHYs", self.styles['SectionHeader'])
        self.story.append(title)
        self.story.append(Spacer(1, 0.12*inch))
        
        whys_data = DataNormalizer.safe_get(self.data, '3WHYs', {})
        
        if isinstance(whys_data, dict) and whys_data:
            # Show parent 3WHYs summary card
            card = self.create_component_card(whys_data)
            self.story.append(card)
            self.story.append(Spacer(1, 0.12*inch))

            # Show individual detail cards if they exist
            details = DataNormalizer.ensure_list(DataNormalizer.safe_get(whys_data, 'details', []))
            for detail_item in details:
                if isinstance(detail_item, dict):
                    detail_card = self.create_component_card(detail_item)
                    self.story.append(detail_card)
                    self.story.append(Spacer(1, 0.12*inch))
        else:
            self.story.append(Paragraph("No 3 WHYs data available.", self.styles['CustomBody']))
        
        self.story.append(PageBreak())
    
    def create_close_plan_section(self):
        """Create the close plan section with compact visualization."""
        if not self.config.sections['close_plan']:
            return
        
        close_plan_data = DataNormalizer.safe_get(self.data, 'CLOSE_PLAN', {})
        
        if not close_plan_data:
            return
        
        title = Paragraph("Close Plan Analysis", self.styles['SectionHeader'])
        self.story.append(title)
        self.story.append(Spacer(1, 0.12*inch))
        
        # Show overall close plan assessment if available
        if isinstance(close_plan_data, dict):
            # Overall score and comments
            score = DataNormalizer.ensure_numeric(DataNormalizer.safe_get(close_plan_data, 'score', 0))
            max_score = DataNormalizer.ensure_numeric(DataNormalizer.safe_get(close_plan_data, 'max', 10))
            comments = DataNormalizer.safe_get(close_plan_data, 'comments', '')
            
            if comments:
                # Create summary card
                summary_elements = []
                
                # Score visualization
                if score > 0 or max_score > 0:
                    score_bar = self.visualizer.create_score_bar(score, max_score, 100, 10)
                    score_text = f"Close Plan Score: {int(score)}/{int(max_score)}"
                    score_para = Paragraph(f"<b>{score_text}</b>", self.styles['CardTitle'])
                    
                    score_table = Table([[score_para, score_bar]], 
                                       colWidths=[2.5*inch, 1.5*inch])
                    score_table.setStyle(TableStyle([
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ]))
                    summary_elements.append(score_table)
                    summary_elements.append(Spacer(1, 0.1*inch))
                
                # Comments
                comments = emphasize_working_phrases(comments)
                comments_para = Paragraph(str(comments), self.styles['CustomBody'])
                summary_elements.append(comments_para)
                
                # Areas to improve if they exist
                areas_to_improve = DataNormalizer.ensure_list(DataNormalizer.safe_get(close_plan_data, 'areas_to_improve', []))
                if areas_to_improve:
                    summary_elements.append(Spacer(1, 0.1*inch))
                    summary_elements.append(Paragraph("<b>Areas to Improve:</b>", self.styles['CardTitle']))
                    for area in areas_to_improve:
                        if area:
                            summary_elements.append(Paragraph(f"→ {area}", self.styles['ImprovementItem']))
                
                # Create summary card - multi-row to allow page splitting
                summary_data = [[elem] for elem in summary_elements]
                summary_card = Table(summary_data, colWidths=[6.5*inch], splitByRow=True)
                summary_style = [
                    ('BOX', (0, 0), (-1, -1), 2, colors.HexColor('#e0e0e0')),
                    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f9fafb')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 15),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 15),
                    ('TOPPADDING', (0, 0), (0, 0), 15),
                    ('BOTTOMPADDING', (0, -1), (-1, -1), 15),
                    ('TOPPADDING', (0, 1), (-1, -1), 0),
                    ('BOTTOMPADDING', (0, 0), (-1, -2), 0),
                ]
                summary_card.setStyle(TableStyle(summary_style))
                self.story.append(summary_card)
                self.story.append(Spacer(1, 0.15*inch))
        
        # Get close plan details/events
        details = DataNormalizer.ensure_list(DataNormalizer.safe_get(close_plan_data, 'details', []))
        
        if details:
            # Create header for events table
            subtitle = Paragraph("<b>Close Plan Events:</b>", self.styles['CardTitle'])
            self.story.append(subtitle)
            self.story.append(Spacer(1, 0.1*inch))
            
            # Table headers
            headers = ['Event Name', 'Status', 'Positive', 'To Review']
            table_data = [headers]
            
            # Process each event
            for event in details:
                if not isinstance(event, dict):
                    continue
                
                # Extract event data
                name = DataNormalizer.safe_get(event, 'name', 'N/A')
                event_id = DataNormalizer.safe_get(event, 'id', '')
                comments = DataNormalizer.safe_get(event, 'comments', '')
                comments_str = str(comments)
                
                # Determine status based on keywords in comments
                status = 'Unknown'
                status_color = colors.HexColor('#999999')
                
                # More sophisticated status detection
                lower_comments = comments_str.lower()
                if 'completed' in lower_comments and ('positive' in comments_str):
                    if 'to_review' not in comments_str.lower() or (
                        'no owner' in comments_str.lower() or 
                        'owner missing' in comments_str.lower() or 
                        'owner not' in comments_str.lower()):
                        # Completed but may have minor issues
                        status = 'Completed'
                        status_color = colors.HexColor('#4caf50')
                elif 'in progress' in lower_comments:
                    status = 'In Progress'
                    status_color = colors.HexColor('#ff9800')
                elif 'not started' in lower_comments:
                    status = 'Not Started'
                    status_color = colors.HexColor('#f44336')
                elif 'positive' in comments_str and 'completed' in lower_comments:
                    status = 'Completed'
                    status_color = colors.HexColor('#4caf50')
                
                # Extract what's working and not working
                working_text = ''
                not_working_text = ''
                
                if 'POSITIVE:' in comments_str:
                    parts = comments_str.split('POSITIVE:')
                    if len(parts) > 1:
                        working_part = parts[1]
                        if 'TO_REVIEW:' in working_part:
                            working_text = escape(str(working_part.split('TO_REVIEW:')[0].strip()))
                            not_working_text = escape(str(working_part.split('TO_REVIEW:')[1].strip()))
                        else:
                            working_text = escape(str(working_part.strip()))
                
                # Truncate texts for table display
                max_text_length = 110
                if len(working_text) > max_text_length:
                    working_text = working_text[:max_text_length-3] + '...'
                if len(not_working_text) > max_text_length:
                    not_working_text = not_working_text[:max_text_length-3] + '...'

                # Truncate long event names
                if len(name) > 60:
                    name = name[:57] + '...'

                # Create colored status cell
                status_para = Paragraph(f'<font color="#{status_color.hexval()[2:]}">{status}</font>',
                                       self.styles['EventCellText'])

                # Add row to table
                row = [
                    Paragraph(name, self.styles['EventCellText']),
                    status_para,
                    Paragraph(working_text or '-', self.styles['EventCellText']),
                    Paragraph(not_working_text or '-', self.styles['EventCellText'])
                ]
                table_data.append(row)
            
            # Create the events table with adjusted column widths
            col_widths = [2.2*inch, 0.9*inch, 1.7*inch, 1.7*inch]
            events_table = Table(table_data, colWidths=col_widths, repeatRows=1)
            
            # Apply table style
            table_style = [
                # Header row
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                
                # Data rows
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('ALIGN', (1, 1), (1, -1), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0e0e0')),
                
                # Row padding
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ]
            
            # Alternate row colors for better readability
            for i in range(1, len(table_data)):
                if i % 2 == 0:
                    table_style.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f9fafb')))
            
            events_table.setStyle(TableStyle(table_style))
            self.story.append(events_table)
            
            # Add summary statistics
            if len(details) > 0:
                self.story.append(Spacer(1, 0.12*inch))
                
                # Count statuses based on parsed comments
                completed_count = 0
                in_progress_count = 0
                not_started_count = 0
                
                for e in details:
                    if isinstance(e, dict):
                        comments = str(DataNormalizer.safe_get(e, 'comments', '')).lower()
                        if 'completed' in comments and 'positive' in comments:
                            completed_count += 1
                        elif 'in progress' in comments:
                            in_progress_count += 1
                        elif 'not started' in comments:
                            not_started_count += 1
                
                total_events = len(details)
                unknown_count = total_events - (completed_count + in_progress_count + not_started_count)
                
                # Create summary statistics table
                stats_data = [
                    ['Total Events', 'Completed', 'In Progress', 'Not Started'],
                    [str(total_events), str(completed_count), str(in_progress_count), str(not_started_count)]
                ]
                
                stats_table = Table(stats_data, colWidths=[1.6*inch, 1.6*inch, 1.6*inch, 1.6*inch])
                stats_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f5f7fa')),
                    ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 1), (-1, 1), 14),
                    ('TOPPADDING', (0, 0), (-1, 0), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                    ('TOPPADDING', (0, 1), (-1, 1), 10),
                    ('BOTTOMPADDING', (0, 1), (-1, 1), 10),
                    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#667eea')),
                ]))
                self.story.append(KeepTogether(stats_table))

        self.story.append(PageBreak())
    
    def create_data_quality_section(self):
        """Create the data quality warnings section."""
        if not self.config.sections['data_quality']:
            return
        
        warnings = DataNormalizer.ensure_list(
            DataNormalizer.safe_get(self.data, 'data_quality_warnings', [])
        )
        
        if not warnings:
            return
        
        title = Paragraph("Data Quality Report", self.styles['SectionHeader'])
        self.story.append(title)
        self.story.append(Spacer(1, 0.12*inch))
        
        description = Paragraph(
            "<i>The following data quality issues were identified during the assessment. "
            "These should be addressed to improve the accuracy and completeness of the MEDDPICC evaluation.</i>",
            self.styles['CustomBody']
        )
        self.story.append(description)
        self.story.append(Spacer(1, 0.15*inch))
        
        # Create warning entries
        for i, warning in enumerate(warnings, 1):
            if warning:
                warning_text = escape(str(f"<b>ISSUE#{i}</b> {warning}"))
                warning_para = Paragraph(warning_text, self.styles['CustomBody'])
                self.story.append(warning_para)
                self.story.append(Spacer(1, 0.15*inch))
        
        self.story.append(Spacer(1, 0.15*inch))
        
        # Summary table
        warning_count = len(warnings)
        summary_data = [
            ['Total Issues Identified', str(warning_count)]
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 1.5*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, 0), colors.HexColor('#667eea')),
            ('TEXTCOLOR', (0, 0), (0, 0), colors.white),
            ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('ALIGN', (0, 0), (0, 0), 'LEFT'),
            ('ALIGN', (1, 0), (1, 0), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#f5f7fa')),
            ('TEXTCOLOR', (1, 0), (1, 0), colors.HexColor('#1a1a1a')),
            ('FONTNAME', (1, 0), (1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#667eea')),
        ]))
        self.story.append(summary_table)
        
        self.story.append(PageBreak())
    
    def create_appendix_section(self):
        """Create the appendix with original opportunity data."""
        if not self.config.sections['appendix']:
            return
        
        original_data = DataNormalizer.safe_get(self.data, 'original_opportunity_data', '')
        
        if not original_data or not str(original_data).strip():
            return
        
        title = Paragraph("Appendix: Original Opportunity Data", self.styles['SectionHeader'])
        self.story.append(title)
        self.story.append(Spacer(1, 0.1*inch))
        
        description = Paragraph(
            "<i>This section contains the raw opportunity data as originally captured.</i>",
            self.styles['CustomBody']
        )
        self.story.append(description)
        self.story.append(Spacer(1, 0.12*inch))
        
        # Format and escape text
        data_text = escape(str(original_data))

        # Add paragraphs
        lines = data_text.split('\n')
        for line in lines:
            if line.strip():
                line_para = Paragraph(line, self.styles['AppendixText'])
            else:
                line_para = Paragraph('&nbsp;', self.styles['AppendixText'])
            self.story.append(line_para)
    
    def generate(self):
        """Generate the complete PDF report."""
        try:
            # Build report sections based on configuration
            if self.config.sections['cover_page']:
                self.create_cover_page()
            
            if self.config.sections['executive_summary']:
                self.create_executive_summary()
            
            if self.config.sections['meddpicc_analysis']:
                self.create_meddpicc_section()
            
            if self.config.sections['three_whys']:
                self.create_whys_section()
            
            if self.config.sections['close_plan']:
                self.create_close_plan_section()
            
            if self.config.sections['data_quality']:
                self.create_data_quality_section()
            
            if self.config.sections['appendix']:
                self.create_appendix_section()
            
            # Remove trailing PageBreak to avoid an empty last page
            while self.story and isinstance(self.story[-1], PageBreak):
                self.story.pop()

            # Build PDF
            self.doc.build(
                self.story,
                canvasmaker=lambda *args, **kwargs: NumberedCanvas(
                    *args,
                    config=self.config,
                    logo1_path=self.logo1_path,
                    logo2_path=self.logo2_path,
                    account_name=self.account_name,
                    opportunity_name=self.opportunity_name,
                    **kwargs
                )
            )
            print(f"Report generated successfully: {self.output_filename}")
            
        except Exception as e:
            print(f"Error generating report: {e}")
            raise


# Example usage
if __name__ == "__main__":
    json_file = "elecar_opportunity.json"
    output_file = "elecar_opportunity_report.pdf"
    logo1 = "company_logo.jpg"
    logo2 = "solution_consulting.png"
    
    try:
        # Create configuration
        config = ReportConfig()
        
        # Example: Customize what to include
        # config.sections['appendix'] = False  # Hide appendix
        # config.sections['close_plan'] = True  # Show close plan section
        # config.meddpicc_components['examples'] = False  # Hide examples
        # config.style_options['example_style'] = 'separate'  # Show examples on separate lines
        
        # Control probability section independently
        # config.executive_components['probability_section'] = False  # Hide probability section
        # config.executive_components['overall_assessment'] = True  # Keep overall assessment
        
        # Generate report
        report = MEDDPICCReport(
            json_file,
            output_file,
            config=config,
            logo1_path=logo1 if os.path.exists(logo1) else None,
            logo2_path=logo2 if os.path.exists(logo2) else None
        )
        report.generate()
        
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")