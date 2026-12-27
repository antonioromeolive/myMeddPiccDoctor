# ------------------------------------------------------------------------------
# File:          account_plan_report.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import json
import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, 
    PageBreak, Image, KeepTogether, Flowable
)
from reportlab.graphics.shapes import Drawing, Rect, Circle
from reportlab.pdfgen import canvas
import textwrap
import rom_const as rc

# Configuration for enabling/disabling sections
REPORT_SECTIONS = {
    'executive_summary': True,
    'overall_scores': True,
    'strategic_priorities': True,
    'initiatives': True,
    'use_cases': True,   
    'partners': True,
    'actions': True,
    'metrics_details': True,
    'original_data': True
}

# Color scheme
THEME_BLUE = colors.HexColor('#1E3A5F')
THEME_ORANGE = colors.HexColor('#F37021')
THEME_LIGHT_BLUE = colors.HexColor('#E8F4F8')
THEME_GRAY = colors.HexColor('#666666')
THEME_LIGHT_GRAY = colors.HexColor('#F5F5F5')

class NumberedCanvas(canvas.Canvas):
    """Custom canvas to add page numbers and footer"""
    def __init__(self, *args, **kwargs):
        # Extract custom parameters before passing to Canvas
        self.account_name = kwargs.pop('account_name', '')
        self.logo1_path = kwargs.pop('logo1_path', None)
        self.logo2_path = kwargs.pop('logo2_path', None)
        
        # Initialize the canvas with remaining parameters
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        """Add page number and footer to each page."""
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_footer()
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_footer(self):

    # Draw a subtle gray line across the page above the footer
        self.saveState()
        self.setStrokeColor(THEME_GRAY)
        self.setLineWidth(0.7)
        # Draw line from left margin to right margin (adjust as needed)
        left_margin = 0.25 * inch
        right_margin = 9.0 * inch - 0.75 * inch  # for letter size, adjust for A4 if needed
        y_line = 0.7 * inch  # slightly above the footer content
        self.line(left_margin, y_line, right_margin, y_line)
        self.restoreState()
   
        self.setFont("Helvetica", 9)
        
        # Add logos if available
        y_pos = 0.36 * inch
        if self.logo1_path and os.path.exists(self.logo1_path):
            try:
                self.drawImage(self.logo1_path, 0.5 * inch, y_pos, width=0.8*inch, height=0.3*inch, preserveAspectRatio=True)
            except:
                pass
        
        if self.logo2_path and os.path.exists(self.logo2_path):
            try:
                self.drawImage(self.logo2_path, 7.0 * inch, y_pos, width=0.8*inch, height=0.3*inch, preserveAspectRatio=True)
            except:
                pass
        
        # Account name in center
        self.setFillColor(THEME_GRAY)
        self.drawCentredString(4.25 * inch, y_pos + 0.1*inch, self.account_name)
        
        # Page number
        self.drawRightString(8 * inch, y_pos + 0.1*inch, f"Page {self._pageNumber}")

class CompactScoreGauge(Flowable):
    """Compact gauge with criterion details for 2-column layout"""
    def __init__(self, score, max_score, name, comments, areas_to_improve):
        Flowable.__init__(self)
        self.name = name
        self.comments = comments
        self.areas_to_improve = areas_to_improve
        self.width = 3.4 * inch
        self.height = 2.2 * inch
        
        # Safe score conversion
        try:
            self.score = float(score)
        except (TypeError, ValueError):
            self.score = 0.0
        
        # Safe max_score conversion with minimum value
        try:
            self.max_score = max(float(max_score), 1.0)
        except (TypeError, ValueError):
            self.max_score = 1.0
        
        # Calculate percentage, ensuring it's never exactly 0 due to module bug
        self.percentage = max((self.score / self.max_score) * 100, 0.001)


    def wrap(self, availWidth, availHeight):
        return (self.width, self.height)
    
    def draw(self):
        c = self.canv
        
        # Draw border
        c.setStrokeColor(THEME_LIGHT_GRAY)
        c.setLineWidth(0.5)
        c.roundRect(0, 0, self.width, self.height, 5)
        
        # Title background
        c.setFillColor(THEME_LIGHT_BLUE)
        from reportlab.graphics.shapes import Drawing, Rect
        from reportlab.graphics import renderPDF
        title_bg = Drawing(self.width, 25)
        title_rect = Rect(0, 0, self.width, 25)
        title_rect.fillColor = THEME_LIGHT_BLUE
        title_rect.strokeColor = None
        title_bg.add(title_rect)
        renderPDF.draw(title_bg, c, 0, self.height - 25)
        
        # Title text
        c.setFont("Helvetica-Bold", 10)
        c.setFillColor(THEME_BLUE)
        # Truncate name if too long
        display_name = self.name[:35] + '...' if len(self.name) > 35 else self.name
        c.drawString(5, self.height - 18, display_name)
        
        # Draw circular gauge
        gauge_x = 30
        gauge_y = self.height - 80
        radius = 25
        
        # Background circle
        c.setFillColor(THEME_LIGHT_GRAY)
        c.setStrokeColor(THEME_LIGHT_GRAY)
        c.circle(gauge_x, gauge_y, radius, fill=1, stroke=0)
        
        # Score arc using pie wedge
        from reportlab.graphics.shapes import Wedge
        from reportlab.graphics import renderPDF
        
        # Determine color
        if self.percentage >= rc.SCORE_THRESHOLD_HIGH:
            gauge_color = colors.green
        elif self.percentage >= rc.SCORE_THRESHOLD_MID:
            gauge_color = THEME_ORANGE
        else:
            gauge_color = colors.red
        
        # Draw progress arc
        if self.percentage > 0:
            d = Drawing(radius*2, radius*2)
            angle = 360 * (self.percentage / 100)
            wedge = Wedge(radius, radius, radius, -90, -90 + angle)
            wedge.fillColor = gauge_color
            wedge.strokeColor = None
            d.add(wedge)
            renderPDF.draw(d, c, gauge_x - radius, gauge_y - radius)
        
        # Inner white circle
        c.setFillColor(colors.white)
        c.circle(gauge_x, gauge_y, radius - 8, fill=1, stroke=0)
        
        # Score text in center
        c.setFont("Helvetica-Bold", 11)
        c.setFillColor(THEME_BLUE)
        tmp_max_score = self.max_score if self.max_score > 0 else 1
        score_text = f"{self.score}/{tmp_max_score}"
        text_width = c.stringWidth(score_text, "Helvetica-Bold", 11)
        c.drawString(gauge_x - text_width/2, gauge_y - 3, score_text)
        
        # Percentage below score
        c.setFont("Helvetica", 8)
        c.setFillColor(gauge_color)
        pct_text = f"{self.percentage:.0f}%"
        pct_width = c.stringWidth(pct_text, "Helvetica", 8)
        c.drawString(gauge_x - pct_width/2, gauge_y - 15, pct_text)
        
        # Comments section
        text_x = 70
        text_y = self.height - 55
        text_width = self.width - text_x - 10
        
        # Comments
        if self.comments:
            c.setFont("Helvetica", 7)
            c.setFillColor(THEME_GRAY)
            # Word wrap comments
            words = self.comments.split()
            lines = []
            current_line = []
            for word in words:
                test_line = ' '.join(current_line + [word])
                if c.stringWidth(test_line, "Helvetica", 7) < text_width:
                    current_line.append(word)
                else:
                    if current_line:
                        lines.append(' '.join(current_line))
                    current_line = [word]
            if current_line:
                lines.append(' '.join(current_line))
            
            # Draw up to 3 lines of comments
            for i, line in enumerate(lines[:3]):
                c.drawString(text_x, text_y - (i * 10), line)
            
            text_y -= len(lines[:3]) * 10 + 5
        
        # Areas to improve (compact)
        if self.areas_to_improve and text_y > 20:
            c.setFont("Helvetica-Bold", 7)
            c.setFillColor(THEME_ORANGE)
            c.drawString(text_x, text_y, "Improvements:")
            
            c.setFont("Helvetica", 6)
            c.setFillColor(THEME_GRAY)
            text_y -= 10
            
            # Join all areas to improve with bullet points
            areas_text = " • ".join(self.areas_to_improve)
            
            # Word wrap to fit available width
            words = areas_text.split()
            lines = []
            current_line = []
            for word in words:
                test_line = ' '.join(current_line + [word])
                if c.stringWidth(test_line, "Helvetica", 6) < text_width:
                    current_line.append(word)
                else:
                    if current_line:
                        lines.append(' '.join(current_line))
                    current_line = [word]
            if current_line:
                lines.append(' '.join(current_line))
            
            # Draw as many lines as will fit in the remaining space
            max_lines = int((text_y - 5) / 8)
            for i, line in enumerate(lines):
                if i >= max_lines:
                    # If there are more lines, add ellipsis to the last shown line
                    if i > 0 and len(lines) > max_lines:
                        prev_line = lines[i-1]
                        if len(prev_line) > 3:
                            c.drawString(text_x, text_y - ((i-1) * 8), prev_line[:-3] + "...")
                    break
                c.drawString(text_x, text_y - (i * 8), line)


class ScoreGauge(Flowable):
    """Custom flowable for score gauge visualization"""
    def __init__(self, score, max_score, width=200, height=100, title=""):
        Flowable.__init__(self)
        self.score = float(score) if score is not None else 0.0
        self.width = width
        self.height = height
        self.title = title

        try:
            # Attempt to convert max_score to a float.
            num_max_score = float(max_score)
            # If it's zero or less, default to 1 to prevent division by zero.
            self.max_score = num_max_score if num_max_score > 0 else 1.0
        except (ValueError, TypeError):
            # If max_score is None, an empty string, or non-numeric, default to 1.
            self.max_score = 1.0

        self.percentage = (self.score / self.max_score) * 100        
    
    def draw(self):
        # Draw gauge background
        c = self.canv
        
        # Title
        if self.title:
            c.setFont("Helvetica-Bold", 10)
            c.setFillColor(THEME_BLUE)
            c.drawCentredString(self.width/2, self.height - 15, self.title)
        
        # Gauge arc
        from reportlab.graphics.shapes import Drawing, Wedge, String
        from reportlab.graphics import renderPDF
        
        d = Drawing(self.width, self.height)
        
        # Background arc
        arc_bg = Wedge(self.width/2, 20, 60, 0, 180, 50)
        arc_bg.fillColor = THEME_LIGHT_GRAY
        arc_bg.strokeColor = None
        d.add(arc_bg)
        
        # --- THIS IS THE FIX ---
        # Only draw the score arc if the percentage is greater than zero
        # If the angle is zero, change it to a tiny non-zero number to avoid the bug.


        # Score arc
        angle = 180 * (self.percentage / 100)
        if angle == 0:
            angle = 0.0001  # A "magic number" to trick reportlab

        arc_score = Wedge(self.width/2, 20, 60, 0, angle, 50)
        
        # Color based on percentage
        if self.percentage >= rc.SCORE_THRESHOLD_HIGH:
            arc_score.fillColor = colors.green
        elif self.percentage >= rc.SCORE_THRESHOLD_MID:
            arc_score.fillColor = THEME_ORANGE
        else:
            arc_score.fillColor = colors.red
        arc_score.strokeColor = None
        d.add(arc_score)
        
        # Score text
        tmp_maxscore = self.max_score if self.max_score > 0 else 1
        score_text = String(self.width/2, 30, f"{self.score}/{tmp_maxscore}")
        score_text.fontSize = 14
        score_text.fontName = "Helvetica-Bold"
        score_text.textAnchor = 'middle'
        score_text.fillColor = THEME_BLUE
        d.add(score_text)
        
        # Percentage text
        pct_text = String(self.width/2, 10, f"{self.percentage:.0f}%")
        pct_text.fontSize = 10
        pct_text.fontName = "Helvetica"
        pct_text.textAnchor = 'middle'
        pct_text.fillColor = THEME_GRAY
        d.add(pct_text)
        
        renderPDF.draw(d, c, 0, 0)

class AccountPlanReport:
    def __init__(self, json_file_path, output_path="account_plan_report.pdf", 
                 logo1_path=None, logo2_path=None):
        
        # ADD THIS LINE FOR DEBUGGING
        #print(f"--- DEBUG: Attempting to load JSON data from: '{json_file_path}' ---")
   
        
        """Initialize the report generator"""
        self.json_file_path = json_file_path
        self.output_path = output_path
        self.logo1_path = logo1_path
        self.logo2_path = logo2_path
        self.data = self.load_json_data()
        self.styles = self.setup_styles()
        self.story = []
        
    def load_json_data(self):
        """Load JSON data from file"""
        with open(self.json_file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def setup_styles(self):
        """Setup custom paragraph styles"""
        styles = getSampleStyleSheet()

        styles.add(ParagraphStyle(
            name='Centered',
            parent=styles['Normal'],
            alignment=TA_CENTER
        ))        

        # Title style
        styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=styles['Title'],
            fontSize=24,
            textColor=THEME_BLUE,
            spaceAfter=30,
            alignment=TA_CENTER
        ))
        

        # Title style
        styles.add(ParagraphStyle(
            name='RatingStyle',
            parent=styles['Normal'],
            fontSize=10,
            textColor=THEME_BLUE,
        ))


        # Section header style
        styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=styles['Heading1'],
            fontSize=16,
            textColor=THEME_BLUE,
            spaceAfter=12,
            spaceBefore=20,
            leftIndent=0,
            borderWidth=2,
            borderColor=THEME_ORANGE,
            borderPadding=5
        ))
        
        # Subsection header style
        styles.add(ParagraphStyle(
            name='SubsectionHeader',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=THEME_ORANGE,
            spaceAfter=10,
            spaceBefore=10
        ))
        
        # Small text style
        styles.add(ParagraphStyle(
            name='SmallText',
            parent=styles['Normal'],
            fontSize=8,
            textColor=THEME_GRAY
        ))

        # Small text style
        styles.add(ParagraphStyle(
            name='SmallTextCentered',
            parent=styles['Normal'],
            fontSize=8,
            textColor=THEME_GRAY,
            alignment=TA_CENTER
        ))


        # Rating styles
        for rating, color in [('Excellent', colors.green), ('Good', colors.green),
                              ('Fair', THEME_ORANGE), ('Poor', colors.red)]:
            styles.add(ParagraphStyle(
                name=f'Rating{rating}',
                parent=styles['Normal'],
                fontSize=10,
                textColor=color,
                alignment=TA_CENTER
            ))

        # Rating styles SMALLER
        for rating, color in [('Excellent', colors.green), ('Good', colors.green),
                              ('Fair', THEME_ORANGE), ('Poor', colors.red)]:
            styles.add(ParagraphStyle(
                name=f'RatingSmall{rating}',
                parent=styles['Normal'],
                fontSize=8,
                textColor=color,
                alignment=TA_CENTER
            ))



        return styles
    
    def add_title_page(self):
        """Add title page with account information"""

        if self.logo1_path and os.path.exists(self.logo1_path):
            try:
                img = Image(self.logo1_path, width=2*inch, height=0.8*inch)
                img.hAlign = 'CENTER'
                self.story.append(img)
                self.story.append(Spacer(1, 0.1*inch))
            except Exception as e:
                print(f"Warning: Could not load logo: {e}")

       
        # Title
        title = Paragraph("Account Plan Assessment Report", self.styles['CustomTitle'])
        self.story.append(title)
        
        # Account name
        account_name = self.data.get('account_name', 'Unknown Account')
        account_para = Paragraph(f"<b>{account_name}</b>", self.styles['CustomTitle'])
        self.story.append(account_para)
        
        # Account code
        account_code = self.data.get('account_code', '')
        if account_code:
            code_para = Paragraph(f"Account Code: {account_code}", self.styles['Normal'])
            self.story.append(code_para)
        
        self.story.append(Spacer(1, 0.5*inch))
        
        # Overall rating box
        overall_rating = self.data.get('overall_rating', 'Not Rated').upper()
        rating_color = {
            'EXCELLENT': colors.green,
            'GOOD': colors.green,
            'FAIR': THEME_ORANGE,
            'POOR': colors.red
        }.get(overall_rating, THEME_GRAY)
        
        rating_data = [[Paragraph(f"<b>Overall Rating</b>", self.styles['RatingStyle'])],
                      [Paragraph(f"<font size='18' color='{rating_color.hexval()}'><b>{overall_rating}</b></font>", 
                                self.styles['Centered'])]]
        rating_table = Table(rating_data, colWidths=[4*inch], rowHeights=[0.38*inch, 0.4*inch])
       
        rating_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('BOX', (0, 0), (-1, -1), 2, THEME_BLUE),
            ('BACKGROUND', (0, 0), (-1, 0), THEME_LIGHT_BLUE),
            ('TOPPADDING', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ]))
        self.story.append(rating_table)
        
        # Report generation date
        self.story.append(Spacer(1, 0.3*inch))
        date_para = Paragraph(f"Report Generated: {datetime.now().strftime('%B %d, %Y')}", 
                             self.styles['SmallTextCentered'])
        self.story.append(date_para)
        
   
    def add_executive_summary(self):
        """Add executive summary section"""
        if not REPORT_SECTIONS['executive_summary']:
            return
            
        self.story.append(Paragraph("Executive Summary", self.styles['SectionHeader']))
        
        # Overall assessment
        assessment = self.data.get('overall_assessment', '')
        if assessment:
            self.story.append(Paragraph(assessment, self.styles['Normal']))
            self.story.append(Spacer(1, 0.2*inch))


        # Score gauge
        overall_score = self.data.get('overall_score', {})
        if overall_score:
            gauge = ScoreGauge(
                overall_score.get('total', 0),
                overall_score.get('max', 50),
                width=200,
                height=100,
                title="Overall Score"
            )

            # Wrap gauge in a centered table
            gauge_table = Table([[gauge]], colWidths=[7*inch])
            gauge_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            self.story.append(gauge_table)
            self.story.append(Spacer(1, 0.2*inch))

        relationship_map_present = self.data.get('relationship_map_present', '')
        if relationship_map_present:
            self.story.append(Paragraph("<b>Relationship Map is present</b>", self.styles['RatingExcellent']))
            self.story.append(Spacer(1, 0.2*inch))
        else:
            self.story.append(Paragraph("<b>Relationship Map is NOT present</b>", self.styles['RatingPoor']))
            self.story.append(Spacer(1, 0.2*inch))

        # Data quality warnings
        """
        warnings = self.data.get('data_quality_warnings', [])
        if warnings:
            self.story.append(Paragraph("<b>Data Quality Warnings:</b>", self.styles['Normal']))
            for warning in warnings:
                self.story.append(Paragraph(f"• {warning}", self.styles['Normal']))
        """
        warnings = self.data.get('data_quality_warnings', [])
        if warnings:
            warning_flowables = [Paragraph("<b>Data Quality Warnings:</b>", self.styles['Normal'])]
            for warning in warnings:
                warning_flowables.append(Paragraph(f"• {warning}", self.styles['Normal']))
            self.story.append(KeepTogether(warning_flowables))

        self.story.append(Spacer(1, 0.1*inch))
        self.story.append(PageBreak())

    def add_criteria_scores(self):
        """Add detailed criteria scores section with compact gauges"""
        if not REPORT_SECTIONS['overall_scores']:
            return
            
        criteria = self.data.get('criteria', [])
        if not criteria:
            return
        
        self.story.append(Paragraph("Assessment Criteria", self.styles['SectionHeader']))
        
        # Create a 2-column layout for criteria
        criteria_rows = []
        for i in range(0, len(criteria), 2):
            row = []
            for j in range(2):
                if i + j < len(criteria):
                    criterion = criteria[i + j]
                    # Create a compact criterion display with gauge

                    gauge = CompactScoreGauge(
                        criterion.get('score', 0),
                        criterion.get('max', 10),
                        criterion.get('name', 'Unknown'),
                        criterion.get('comments', ''),
                        criterion.get('areas_to_improve', [])
                        )
                    row.append(gauge)
                else:
                    row.append('')  # Empty cell if odd number of criteria
            criteria_rows.append(row)
        
        # Create table with 2 columns
        criteria_table = Table(criteria_rows, colWidths=[3.5*inch, 3.5*inch])
        criteria_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ]))
        
        self.story.append(criteria_table)
        self.story.append(Spacer(1, 0.1*inch))
        self.story.append(PageBreak())
    
    def add_strategic_priorities(self):
        """Add strategic priorities section with consistent table format"""
        if not REPORT_SECTIONS['strategic_priorities']:
            return

        self.story.append(Paragraph("Strategic Priorities", self.styles['SectionHeader']))
        self.story.append(Spacer(1, 0.1*inch))

        # Metrics summary if available
        metrics = self.data.get('strategic_priorities_metrics', {})
        if metrics and REPORT_SECTIONS['metrics_details']:
            self.add_metrics_summary(metrics, "Strategic Priorities Metrics")

        priorities = self.data.get('strategic_priorities', [])

        self.story.append(Spacer(1, 0.3*inch))
      
        if priorities:
            # Create consistent table format
            table_data = [['Priority', 'Comments', 'Improvements']]
            
            for priority in priorities:
                name = priority.get('name', 'Unknown')
                comments = priority.get('comments', '')
                areas = priority.get('areas_to_improve', [])
                improvements = "\n• ".join(areas) if areas else ""
                
                table_data.append([
                    Paragraph(str(name), self.styles['Normal']),
                    Paragraph(comments, self.styles['SmallText']),
                    Paragraph(improvements, self.styles['SmallText'])
                ])
            
            priority_table = Table(table_data, colWidths=[2.5*inch, 2.5*inch, 2*inch])
            priority_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), THEME_BLUE),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 0.5, THEME_GRAY),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, THEME_LIGHT_GRAY]),
            ]))

            self.story.append(priority_table)
        else:
            self.story.append(Paragraph("<b>No strategic priorities were identified for this account.</b>", self.styles['RatingPoor']))

        return  # end of add_strategic_priorities

    def add_initiatives(self):
        """Add initiatives section"""
        if not REPORT_SECTIONS['initiatives']:
            return
            
        initiatives = self.data.get('initiatives', [])

        self.story.append(PageBreak())
        self.story.append(Paragraph("Initiatives", self.styles['SectionHeader']))

        # Add metrics if available
        metrics = self.data.get('initiatives_metrics', {})
        if metrics and REPORT_SECTIONS['metrics_details']:
            self.story.append(Spacer(1, 0.1*inch))
            self.add_metrics_summary(metrics, "Initiatives Metrics")
        
        self.story.append(Spacer(1, 0.3*inch))

        if initiatives:
            # Create initiatives table
            table_data = [['Initiative', 'Rating', 'Comments', 'Improvements']]
            
            for init in initiatives:
                rating = init.get('rating', 'Not Rated')
                rating_style = self.styles.get(f'Rating{rating}', self.styles['Normal'])
                
                improvements = "\n".join(init.get('areas_to_improve', []))
                
                table_data.append([
                    Paragraph(str(init.get('name', 'Unknown')), self.styles['Normal']),
                    Paragraph(rating, rating_style),
                    Paragraph(init.get('comments', ''), self.styles['SmallText']),
                    Paragraph(improvements, self.styles['SmallText'])
                ])
            
            init_table = Table(table_data, colWidths=[2*inch, 0.8*inch, 2.2*inch, 2*inch])
            init_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), THEME_BLUE),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 0.5, THEME_GRAY),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, THEME_LIGHT_GRAY]),
            ]))
            self.story.append(init_table)
        
        else:
            self.story.append(Paragraph("<b>No initiatives were identified for this account.</b>", self.styles['RatingPoor']))

        return  # end of add_initiatives

        

    def add_use_cases(self):
        """Add use cases section"""
        if not REPORT_SECTIONS['use_cases']:
            return
            
        use_cases = self.data.get('use_cases', [])
    
        self.story.append(PageBreak())
        self.story.append(Paragraph("Use Cases", self.styles['SectionHeader']))
        
        # Add metrics if available
        metrics = self.data.get('use_cases_metrics', {})
        if metrics and REPORT_SECTIONS['metrics_details']:
            self.story.append(Spacer(1, 0.2*inch))
            self.add_metrics_summary(metrics, "Use Cases Metrics")

        self.story.append(Spacer(1, 0.4*inch))

        if use_cases:
            # Create use cases table
            table_data = [['Use Case', 'Rating', 'Users', 'Savings', 'Comments']]
            
            for uc in use_cases:
                rating = uc.get('rating', 'Not Rated')
                rating_style = self.styles.get(f'RatingSmall{rating}', self.styles['SmallText'])
                
                # Format savings
                savings = uc.get('annualized_savings', 0)
                if isinstance(savings, (int, float)) and savings > 0:
                    savings_text = f"${savings:,.0f}"
                else:
                    savings_text = "$0"

                users = uc.get('number_of_users', 0)
                users_text = "N/A" if users is None else str(users)

                table_data.append([
                    Paragraph(str(uc.get('name', 'Unknown')), self.styles['SmallText']),
                    Paragraph(rating, rating_style),
                    Paragraph(users_text, self.styles['SmallText']),
                    Paragraph(savings_text, self.styles['SmallText']),
                    Paragraph(uc.get('comments', ''), self.styles['SmallText'])
                ])

            uc_table = Table(table_data, colWidths=[2.5*inch, 0.7*inch, 1*inch, 0.8*inch, 2*inch])
            uc_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), THEME_BLUE),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 0), (2, -1), 'CENTER'),
                ('ALIGN', (3, 0), (3, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 0.5, THEME_GRAY),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, THEME_LIGHT_GRAY]),
            ]))
            
            self.story.append(uc_table)
        else:
            self.story.append(Paragraph("<b>No use cases were identified for this account.</b>", self.styles['RatingPoor']))

        return  # end of add_use_cases

    def add_partners(self):
        """Add partners section with consistent table format"""
        if not REPORT_SECTIONS['partners']:
            return
            
        partners = self.data.get('partners', [])

        self.story.append(PageBreak())
        self.story.append(Paragraph("Partners", self.styles['SectionHeader']))

        # Add metrics if available
        metrics = self.data.get('partners_metrics', {})
        if metrics and REPORT_SECTIONS['metrics_details']:
            self.story.append(Spacer(1, 0.1*inch))
            self.add_metrics_summary(metrics, "Partners Metrics")

        self.story.append(Spacer(1, 0.3*inch))

        if partners:
            # Create consistent table format
            table_data = [['Partner', 'Rating', 'Comments', 'Improvements']]
            
            for partner in partners:
                name = partner.get('name', 'Unknown Partner')
                rating = partner.get('rating', 'Not Rated')
                rating_style = self.styles.get(f'Rating{rating}', self.styles['Normal'])
                comments = partner.get('comments', '')
                areas = partner.get('areas_to_improve', [])
                improvements = "\n• ".join(areas) if areas else ""
                
                table_data.append([
                    Paragraph(str(name), self.styles['Normal']),
                    Paragraph(rating, rating_style),
                    Paragraph(comments, self.styles['SmallText']),
                    Paragraph(improvements, self.styles['SmallText'])
                ])
            
            partner_table = Table(table_data, colWidths=[2*inch, 0.8*inch, 2.2*inch, 2*inch])
            partner_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), THEME_BLUE),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 0.5, THEME_GRAY),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, THEME_LIGHT_GRAY]),
            ]))
            
            self.story.append(partner_table)
        else:
            self.story.append(Paragraph("<b>No partners were identified for this account.</b>", self.styles['RatingPoor']))
        return  # end of add_partners
    
    def add_actions(self):
        """Add actions section"""
        if not REPORT_SECTIONS['actions']:
            return
            
        actions = self.data.get('actions', [])
      
        self.story.append(PageBreak())

        self.story.append(Paragraph("Actions", self.styles['SectionHeader']))
        # Add metrics if available
        metrics = self.data.get('actions_metrics', {})
        if metrics and REPORT_SECTIONS['metrics_details']:
            self.story.append(Spacer(1, 0.2*inch))
            self.add_metrics_summary(metrics, "Actions Metrics")
        
        self.story.append(Spacer(1, 0.4*inch))
            
        if actions:
            # Create actions table
            table_data = [['Action', 'Rating', 'Status', 'Due Date', 'Comments']]
            
            for action in actions:
                rating = action.get('rating', 'Not Rated')
                if rating is None or str(rating).strip() =='':
                    status = "Not Rated"

                rating_style = self.styles.get(f'Rating{rating}', self.styles['Normal'])
                
                status = action.get('status', 'Pending')
                if status is None or str(status).strip() =='':
                    status = "N/A"

                due_date = action.get('due_date', 'N/A') 
                if due_date is None or str(due_date).strip() == '':
                    due_date = 'N/A'

                comments = action.get('comments', '')
                if comments is None:
                    comments = "" 

                improvements = action.get('areas_to_improve', [])
                full_comments = comments
                if not full_comments:
                    full_comments = ""
                
                if improvements:
                    full_comments += "\n" + "\n".join([f"• {imp}" for imp in improvements])
                
                table_data.append([
                    Paragraph(str(action.get('name', 'Unknown')), self.styles['SmallText']),
                    Paragraph(rating, rating_style),
                    Paragraph(status, self.styles['SmallText']),
                    Paragraph(due_date, self.styles['SmallText']),
                    Paragraph(full_comments, self.styles['SmallText'])
                ])
            
            actions_table = Table(table_data, colWidths=[1.5*inch, 0.8*inch, 0.8*inch, 1*inch, 3*inch])
            actions_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), THEME_BLUE),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 0), (2, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 0.5, THEME_GRAY),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, THEME_LIGHT_GRAY]),
            ]))
            
            self.story.append(actions_table)
        else:
            self.story.append(Paragraph("<b>No actions were identified for this account.</b>", self.styles['RatingPoor']))
        
        return  # end of add_actions

    def add_metrics_summary(self, metrics, title):
        """Add a metrics summary table"""
        if not metrics:
            return
        
        summary = metrics.get('metrics_summary', {})
        if not summary:
            return
        
        #self.story.append(Spacer(1, 0.1*inch))
        #self.story.append(Paragraph(f"<b>{title}</b>", self.styles['SubsectionHeader']))
        
        # Summary stats
        total_score = summary.get('total_score', 0)
        total_questions = summary.get('total_questions', 0)
        evaluation = summary.get('evaluation', 'Not Evaluated')
        
        # Determine color based on evaluation
        eval_color = {
            'Excellent': colors.green,
            'Good': colors.green,
            'Fair': THEME_ORANGE,
            'Poor': colors.red
        }.get(evaluation, THEME_GRAY)
        
        tmp_total_question = total_questions if total_questions > 0 else 1
        summary_data = [
            ['Total Score:', f"{total_score}/{tmp_total_question}"],
            ['Evaluation:', evaluation]
        ]
        
        summary_table = Table(summary_data, colWidths=[2*inch, 2*inch])
        summary_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (1, 1), (1, 1), 'Helvetica-Bold'),
            ('TEXTCOLOR', (1, 1), (1, 1), eval_color),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        
        self.story.append(summary_table)
        
        # Detailed metrics if available
        detailed = metrics.get('detailed_metrics', {})
        if detailed and REPORT_SECTIONS['metrics_details']:
            detail_data = [['Question', 'Answer', 'Score']]
            
            for key, value in detailed.items():
                if isinstance(value, dict):
                    question = value.get('question', '')
                    # Wrap long questions
                    if len(question) > 60:
                        question = textwrap.fill(question, 60)
                    
                    answer = value.get('answer', '')
                    score = value.get('score', 0)
                    
                    # Color code based on score
                    answer_color = colors.green if answer == 'Yes' or score == 1 else colors.red
                    
                    detail_data.append([
                        Paragraph(question, self.styles['SmallText']),
                        Paragraph(f"<font color='{answer_color.hexval()}'>{answer}</font>", 
                                 self.styles['SmallText']),
                        str(score)
                    ])
            
            if len(detail_data) > 1:
                detail_table = Table(detail_data, colWidths=[4.5*inch, 0.8*inch, 0.7*inch])
                detail_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), THEME_LIGHT_BLUE),
                    ('ALIGN', (1, 0), (2, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 9),
                    ('GRID', (0, 0), (-1, -1), 0.25, THEME_GRAY),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('TOPPADDING', (0, 1), (-1, -1), 3),
                    ('BOTTOMPADDING', (0, 1), (-1, -1), 3),
                ]))
                
                self.story.append(Spacer(1, 0.1*inch))
                self.story.append(detail_table)
    
        #self.story.append(PageBreak())

    def add_original_data(self):
        """Add original data section at the end"""
        if not REPORT_SECTIONS['original_data']:
            return
            
        original = self.data.get('original_account_data', {})
        if not original:
            return
        
        self.story.append(PageBreak())
        self.story.append(Paragraph("Original Account Data", self.styles['SectionHeader']))
        
        original_text = original.get('data', '')
        if original_text:
            """
            # Split into smaller chunks to avoid overflow
            lines = original_text.split('\n')
            for line in lines[:200]:  # Limit to first 200 lines
                if line.strip():
                    # Clean up special characters
                    line = line.replace('─', '-').replace('═', '=')
                    self.story.append(Paragraph(line, self.styles['SmallText']))
            
            if len(lines) > 200:
                self.story.append(Paragraph("... (truncated for brevity)", self.styles['SmallText']))
            """
            lines = original_text.split('\n')
            for line in lines:
                if line.strip():
                    # Clean up special characters
                    line = line.replace('─', '-').replace('═', '=')
                    self.story.append(Paragraph(line, self.styles['SmallText']))


    
    def generate_report(self):
        """Generate the complete PDF report"""
        # Create PDF with custom canvas
        doc = SimpleDocTemplate(
            self.output_path,
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=1*inch,
            bottomMargin=1*inch
        )
        
        # Build the story
        self.add_title_page()
        
        if REPORT_SECTIONS['executive_summary']:
            self.add_executive_summary()
        
        if REPORT_SECTIONS['overall_scores']:
            self.add_criteria_scores()
        
        if REPORT_SECTIONS['strategic_priorities']:
            self.add_strategic_priorities()
        
        if REPORT_SECTIONS['initiatives']:
            self.add_initiatives()
        
        if REPORT_SECTIONS['use_cases']:
            self.add_use_cases()
        
        if REPORT_SECTIONS['partners']:
            self.add_partners()
        
        if REPORT_SECTIONS['actions']:
            self.add_actions()
        
        if REPORT_SECTIONS['original_data']:
            self.add_original_data()
        
        # Build PDF with custom canvas
        account_name = self.data.get('account_name', 'Account Plan')
        
        def make_canvas(filename, **kwargs):
            """Factory function to create custom canvas"""
            kwargs['account_name'] = account_name
            kwargs['logo1_path'] = self.logo1_path
            kwargs['logo2_path'] = self.logo2_path
            return NumberedCanvas(filename, **kwargs)
        
        doc.build(self.story, canvasmaker=make_canvas)
        
        print(f"Report generated successfully: {self.output_path}")


# Example usage
if __name__ == "__main__":
    # Configuration - modify these paths
    json_file = "elecar_account_plan.json"  # Your JSON file
    output_file = "elecar_account_plan_report.pdf"  # Output PDF name
    logo1 = "company_logo.jpg"  # Path to first logo (optional)
    logo2 = "solution_consulting.png"  # Path to second logo (optional)
    
    # Toggle sections on/off as needed
    REPORT_SECTIONS.update({
        'executive_summary': True,
        'overall_scores': True,
        'strategic_priorities': True,
        'initiatives': True,
        'use_cases': True,
        'partners': True,
        'actions': True,
        'metrics_details': True,  # Detailed metrics questions
        'original_data': True  # Original text data at the end
    })
    
    # Generate the report
    try:
        report = AccountPlanReport(
            json_file_path=json_file,
            output_path=output_file,
            logo1_path=logo1,
            logo2_path=logo2
        )
        report.generate_report()
    except FileNotFoundError as e:
        print(f"Error: Could not find file - {e}")
    except Exception as e:
        print(f"Error generating report: {e}")
        import traceback
        traceback.print_exc()
    
