/* 
 * 3dyne Legacy Tools GPL Source Code
 * 
 * Copyright (C) 1996-2012 Matthias C. Berger & Simon Berger.
 * 
 * This file is part of the 3dyne Legacy Tools GPL Source Code ("3dyne Legacy
 * Tools Source Code").
 *   
 * 3dyne Legacy Tools Source Code is free software: you can redistribute it
 * and/or modify it under the terms of the GNU General Public License as
 * published by the Free Software Foundation, either version 3 of the License,
 * or (at your option) any later version.
 * 
 * 3dyne Legacy Tools Source Code is distributed in the hope that it will be
 * useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General
 * Public License for more details.
 * 
 * You should have received a copy of the GNU General Public License along with
 * 3dyne Legacy Tools Source Code.  If not, see <http://www.gnu.org/licenses/>.
 * 
 * In addition, the 3dyne Legacy Tools Source Code is also subject to certain
 * additional terms. You should have received a copy of these additional terms
 * immediately following the terms and conditions of the GNU General Public
 * License which accompanied the 3dyne Legacy Tools Source Code.
 * 
 * Contributors:
 *     Matthias C. Berger (mcb77@gmx.de) - initial API and implementation
 *     Simon Berger (simberger@gmail.com) - initial API and implementation
 */



// TexBrowser.cc

#include <QApplication>
#include <QDir>
#include <stdlib.h>
#include <QPainter>
#include <QPixmap>
#include <string.h>
#include <unistd.h>
#include <assert.h> // fixme
#include "TexRes.hh"
#include "texture.h"

#include "cdb_service.h"
#include "TexBrowser.hh"
#include <QProgressDialog>
#include "tga.h"

namespace {
class TDPageCanvas : public QWidget
{
public:
	explicit TDPageCanvas( TDPage *owner ) : QWidget( owner ), page( owner ) {}

protected:
	void paintEvent( QPaintEvent *ev ) override
	{
		QPainter painter( this );
		painter.fillRect( ev->rect(), Qt::black );

		int cw = page->cellWidth();
		int ch = page->cellHeight();
		if ( cw <= 0 || ch <= 0 )
			return;

		int r0 = qMax( 0, ev->rect().top() / ch );
		int r1 = qMin( page->numRows() - 1, ev->rect().bottom() / ch );
		int c0 = qMax( 0, ev->rect().left() / cw );
		int c1 = qMin( page->numCols() - 1, ev->rect().right() / cw );

		for ( int r = r0; r <= r1; ++r )
		{
			for ( int c = c0; c <= c1; ++c )
			{
				painter.save();
				painter.translate( c * cw, r * ch );
				painter.setClipRect( 0, 0, cw, ch );
				page->paintCell( &painter, r, c );
				painter.restore();
			}
		}
	}

	void mousePressEvent( QMouseEvent *ev ) override { page->handleMousePress( ev ); }
	void mouseReleaseEvent( QMouseEvent *ev ) override { page->handleMouseRelease( ev ); }
	void mouseDoubleClickEvent( QMouseEvent *ev ) override { page->handleMouseDoubleClick( ev ); }

private:
	TDPage *page;
};
}

#define PMWIDTH		( 64 )
#define PMHEIGHT	( 64 )

int	allmem = 0;
char	actident[256];
static	QWidget*	mag;
static	int	magopen = 0;
static  QFont*	bfont;

extern TexRes *texres_i;

TextureBrowser::TextureBrowser( QWidget* parent, const char* name )
	: QWidget( parent )
{
	if ( name )
		setObjectName( name );

	int	i;
	//resize( 600, 440 );
//	CDB_StartUp( 0 );
	pagenum = 0;
	bfont = new QFont( QApplication::font() );
	bfont->setPointSize( 8 );
	bfont->setBold( false );

	memset( actident, 0, 255 );
	for( i = 0; i < 100; i++ )
	{
		memset( pagelist[i].name, 0, 255 );
	}
	cbox = new QComboBox( this );
//	cbox->setGeometry( 0, 0, 90, 30 );
	if( !cbox )
	{
		wired_i->WOSError( "TextureBrowser: cbox == NULL\n" );
	}

	connect( cbox, SIGNAL( activated( int ) ), this, SLOT( cboxActivatedSlot( int )));
	readArrs();
	oldindex = 0;
	
	resize( 300, 400 );
}

TextureBrowser::~TextureBrowser()
{
	int	i;

//	printf( "freeing %d bytes ...\n", allmem );
	for( i = 0; i < pagenum; i++ )
	{
		if( pagelist[i].widget != NULL )
			delete pagelist[i].widget;
	}
}

void TextureBrowser::readArrs()
{
#if 0
	QDir	dir;
	char	subdirs[100][256];
	char	arrname[256];
	char	ident[255];
	char*	ptr;
	QString	startuppath(256);
	char*	texture_path;
	char	label[255];

	unsigned int	i, i2;
	unsigned int	subdir_num, arr_count = 0;

	texture_path = CDB_GetString( "wired/texture_path" );
	if( texture_path == NULL )
	{
		wired_i->WOSError( "no wired/texture_path found in cdb. please add.\n" );
	}

	startuppath = dir.absPath();
	dir.setCurrent( texture_path );
	dir.setFilter( 0 );
	dir.setFilter( QDir::Dirs );
//	printf( "dirs: %i\n", dir.count() );
	for( i = 0; i < dir.count() - 2; i++ )
	{
		strcpy( subdirs[i], dir[i+2] ); //!!!warning: dir is not an array. this is a fucking operator!!!
		//strcpy( subdirs[i], dir.entryList()->at(i)->path() );
		//printf( "%i: %s\n", i, subdirs[i] );
	}
	subdir_num = dir.count() - 2;

//	printf( "progress\n" );
	
	QProgressDialog*        progress = new QProgressDialog( "Reading arrs ...", "Cancel", subdir_num, this, "progress", TRUE );
	progress->setTotalSteps( subdir_num );
	progress->setStyle( WindowsStyle ); 
	progress->setLabelText( "Reading arrs ..." );
	progress->show();

	dir.setFilter( 0 );
	dir.setFilter( QDir::Files );
	
	dir.setNameFilter( "*.tga" );

	progress->wasCancelled();
	for( i = 0; i < subdir_num; i++ )
	{
		if( !dir.cd( subdirs[i] ))
		{
			printf( "skipping dir.\n" );
			continue;
		}
		progress->setProgress( i );
		sprintf( label, "scanning %s", subdirs[i+1] );
                progress->setLabelText( label );
                if( progress->wasCancelled() )
                {
                        printf( "reading arrs was cancelled\n" );
                        break;
                }
		pagelist[pagenum].widget = new TDPage( subdirs[i], this );
		
		//pagelist[pagenum].widget->setGeometry( 0, 30, width(), height() - 30 );
		if( page )
			pagelist[page].widget->hide();
		else
			pagelist[page].widget->show();

		strcpy( pagelist[page].name, subdirs[i] );
		cbox->insertItem( subdirs[i] );
		//pagelist[pagenum].widget->addEntry( arrname, ident_name );
		connect( pagelist[pagenum].widget, SIGNAL( acceptSignal() ), this, SLOT( acceptSlot()));
		connect( pagelist[pagenum].widget, SIGNAL( clickSignal() ), this, SLOT( clickSlot()));
		
//		printf( "%s: %i\n", subdirs[i], dir.count() );
		for( i2 = 0; i2 < dir.count(); i2++ )
		{
			strcpy( arrname, dir.absFilePath( dir[i2] ));
			strcpy( ident, dir[i2] );
			//addArr( arrname );
			if( (unsigned int)(strchr( ident, '.' )- ident ) > strlen( ident ))
				continue;
			ptr = strchr( ident, '.' );
			*ptr = 0;
			pagelist[pagenum].widget->addEntry( arrname, ident );
			arr_count++;
		}
		pagenum++;
		if( !dir.cdUp() )
		{
			printf( "cannot change up dir.\n" );
			break;
		}
	}
       	progress->setProgress( subdir_num );
 	dir.setCurrent( ( const char* )startuppath );
	delete 	progress;
#endif

	u_list_iter_t	iter;
	texident_t	*ident;
	pagenum = 0;
	int	i;
	
	texres_i->initIdentListIter( &iter );

	for( i = 0; i < 100; i++ )
	{
		pagelist[i].widget = NULL;
	}

	for( ; ( ident = (texident_t * )U_ListIterNext( &iter )); )
	{
		int	page;
		char	type[256], name[256], text[256];
		char	*ptr;

		strcpy( text, ident->ident );

//		printf( "ident: %s\n", text );

		ptr = strchr( text, '/' );
		if( !ptr )
		{
			printf( "bad ident %s\n", text );
			continue;
		}

		*ptr = 0;

		strcpy( type, text );
		strcpy( name, ptr+1 );
	
//		printf( "type: %s name: %s\n", type, name ); 
	

		
		page = pagenum;

		for( i = 0; i < pagenum; i++ )
		{
			if( !pagelist[i].widget )
				continue;

			if( !strcmp( type, ( const char * )pagelist[i].widget->pageName() ))
			{
				page = i;
				break;
			}
		}

		if( !pagelist[page].widget )
		{
//			printf( "adding page %s\n", type );
			pagelist[page].widget = new TDPage( type, this );
			
			//pagelist[pagenum].widget->setGeometry( 0, 30, width(), height() - 30 );
			if( page )
				pagelist[page].widget->hide();
			else
				pagelist[page].widget->show();
			
			strcpy( pagelist[page].name, type );
			cbox->insertItem( page, type );
			//pagelist[pagenum].widget->addEntry( arrname, ident_name );
			connect( pagelist[page].widget, SIGNAL( acceptSignal() ), this, SLOT( acceptSlot()));
			connect( pagelist[page].widget, SIGNAL( clickSignal() ), this, SLOT( clickSlot()));


			
			pagenum++;
		}
		pagelist[page].widget->addEntry( ident->ident, name );
	}
		
	printf( "outside\n" );
	//exit( 0 );

	
}


char* TextureBrowser::setActIdent( char* arg_ident )
{
	char*	ident;
	char*	slash;
	char*	type;
	char*	name;
	int	i;

	assert( arg_ident );
	ident = ( char* )malloc( strlen( arg_ident ) + 1 );
	assert( ident );
	strcpy( ident, arg_ident );
	
	slash = strchr( ident, '/' );
	
	if( slash <= ident || slash > ident + strlen( ident ) )
	{
		printf( "ident has wrong format: %s %p %p\n", arg_ident, arg_ident, slash );
		free( ident );
		return NULL;
	}
	
	*slash = 0;
	type = ident;
	name = slash+1;
//	printf( "type %s name %s\n", type, name );
	for( i = 0; i < pagenum; i++ )
	{
		if( !strcmp( type, pagelist[i].name ))
		{
//			printf( "found page %i\n", i );
			cboxActivatedSlot( i );
			cbox->setCurrentIndex( i );
			pagelist[i].widget->highlightEntry( name );
			break;
		}
	}

	free( ident );
	return actident;
}


void TextureBrowser::cboxActivatedSlot( int index )
{
	if( index < 0 || index >= pagenum || !pagelist[index].widget )
		return;

	//printf( "activated page %s\n", pagelist[index].name );
	if ( oldindex >= 0 && oldindex < pagenum && pagelist[oldindex].widget )
		pagelist[oldindex].widget->hide();
	pagelist[index].widget->show();
	oldindex = index;
}

void TextureBrowser::acceptSlot()
{
	printf( "accept %s\n", actident );
	emit acceptSignal( actident );
}

void TextureBrowser::clickSlot()
{
	printf( "clicked %s\n", actident );
	emit clickSignal( actident );
}

void TextureBrowser::resizeEvent( QResizeEvent* event )
{
	int	i;
	cbox->setGeometry( 0, 0, 90, 25 );
	for( i = 0; i < 100; i++ )
	{
		if( pagelist[i].widget )
			pagelist[i].widget->setGeometry( 0, 25, width(), height() - 25);
	}
}

TDPage::TDPage( char* page_name, QWidget* parent, const char* name )
	: QScrollArea( parent )
{
	if ( name )
		setObjectName( name );

	char*	pal_name;
	FILE*	pal_handle;

	curcol = 0;
	currow = 0;
	entrycount=0;
	actrow = actcol = 0;
	colnum = 4;
	rownum = 1;
	cellw = 72;
	cellh = 81;
	pal = NULL;
	memset( entries, 0, sizeof( entries ) );

	canvas = new TDPageCanvas( this );
	setWidget( canvas );
	setWidgetResizable( false );
	QPalette p = palette();
	p.setColor( QPalette::Window, Qt::black );
	setPalette( p );
	viewport()->setAutoFillBackground( true );
	viewport()->setPalette( p );

	if( page_name == NULL )
	{
		printf( "page name is NULL\n" );
		return;
	}

	if( strlen( page_name ) >=256 )
		page_name[255] = '\0';

	strcpy( myname, page_name );
	setNumCols( 4 );
	setNumRows( 1 );
	setCellWidth( 72 );
	setCellHeight( 81 );
	pal_name = CDB_GetString( "wired/default_pal" );
	if( pal_name != NULL )
	{
		pal_handle = fopen( pal_name, "rb" );
		if( pal_handle != NULL )
		{
			pal = PAL_Read( pal_handle );
			fclose( pal_handle );
		}
		else
		{
			printf( "WARNING: cannot open pal %s (ignored; TGA textures do not need pal)\n", pal_name );
		}
	}
}

void TDPage::updateCanvasSize()
{
	if ( canvas )
		canvas->resize( qMax( 1, colnum * cellw ), qMax( 1, rownum * cellh ) );
}

void TDPage::setNumCols( int c )
{
	colnum = qMax( 1, c );
	updateCanvasSize();
}

void TDPage::setNumRows( int r )
{
	rownum = qMax( 1, r );
	updateCanvasSize();
}

void TDPage::setCellWidth( int w )
{
	cellw = qMax( 1, w );
	updateCanvasSize();
}

void TDPage::setCellHeight( int h )
{
	cellh = qMax( 1, h );
	updateCanvasSize();
}

int TDPage::rowAt( int y ) const
{
	if ( y < 0 || cellh <= 0 )
		return -1;
	int r = y / cellh;
	return ( r < rownum ) ? r : -1;
}

int TDPage::columnAt( int x ) const
{
	if ( x < 0 || cellw <= 0 )
		return -1;
	int c = x / cellw;
	return ( c < colnum ) ? c : -1;
}

void TDPage::updateCell( int row, int col )
{
	if ( canvas && row >= 0 && col >= 0 )
		canvas->update( col * cellw, row * cellh, cellw, cellh );
}

void TDPage::ensureCellVisible( int row, int col )
{
	if ( row >= 0 && col >= 0 )
		ensureVisible( col * cellw + cellw / 2, row * cellh + cellh / 2, cellw / 2, cellh / 2 );
}

TDPage::~TDPage()
{
	int	i;
//	__named_message( "\n" );
	for( i = 0; i < entrycount; i++ )
	{
		if( entries[i] != NULL )
			delete entries[i];
	}
	if( pal != NULL )
		PAL_Free( pal );

}

void TDPage::paintCell( QPainter* painter, int row, int col )
{
	char	text[256];

	int w = cellWidth();
	int h = cellHeight();
	
	int x2 = w - 1;
	int y2 = h - 1;


	//painter->drawLine( x2, 0, x2, y2 );
	//painter->drawLine( 0, y2, x2, y2 );
//	printf( "cell painted. row %d\n", row );
	if( indexOf( row, col ) < entrycount )
	{
		if( entries[indexOf( row, col )]->iserror )
			return;

		entries[indexOf( row, col )]->loadArr( pal );
		
		if( entries[indexOf( row, col )]->iserror )
			return;
		painter->drawPixmap( ( 72 - entries[indexOf( row, col )]->width)/2, (72- entries[indexOf( row, col )]->height )/2  , *entries[indexOf( row, col )]->pixmap );
		if( !entries[indexOf( row, col )]->isanim )
			painter->setPen( Qt::white );
		else
			painter->setPen( Qt::red );

		sprintf( text, "%s"/* (%dx%d)"*/, entries[indexOf( row, col )]->myname/*, entries[indexOf( row, col )]->origx, entries[indexOf( row, col )]->origy*/ );
		painter->setFont( *bfont ); 
		painter->drawText( 1, 65, w - 2, h - 65, Qt::AlignCenter, text );
		if( ( row == actrow ) && ( col == actcol ))
		{
			painter->setPen( QPen( Qt::blue, 1, Qt::SolidLine ) );
			painter->drawRect( 0, 0, x2, y2 );
		}
	}
}

void TDPage::handleMousePress( QMouseEvent* event )
{
	int oldrow = actrow;
	int oldcol = actcol;
	
	QPoint clickpos = event->position().toPoint();

	actrow = rowAt( clickpos.y());
	actcol = columnAt( clickpos.x());

	if( ((actrow == currow) && (actcol >= curcol)) || (actrow == -1) || (actcol == -1) )
		return;
	
	sprintf( actident, "%s/%s", myname, entries[indexOf( actrow, actcol )]->myname );
	emit clickSignal();

	if( ( actrow != oldrow ) || ( actcol != oldcol ))
	{
		updateCell( oldrow, oldcol );
		updateCell( actrow, actcol );
	}
}
	
void TDPage::handleMouseRelease( QMouseEvent* /*event*/ )
{
	if( magopen )
	{
		magopen = 0;
		delete mag;
	}
}

void TDPage::handleMouseDoubleClick( QMouseEvent* event )
{
	QPoint clickpos = event->position().toPoint();

	actrow = rowAt( clickpos.y());
	actcol = columnAt( clickpos.x());
	if( ((actrow == currow) && (actcol >= curcol)) || (actrow == -1) || (actcol == -1) )
		return;

	sprintf( actident, "%s/%s", myname, entries[indexOf( actrow, actcol )]->myname );
//	printf( "double click actident: %s\n", actident );
	emit acceptSignal();
}

void TDPage::addEntry( char* arrname, char* name )
{
	if( curcol == colnum )
	{
		curcol = 0;
		currow++;
		setNumRows( currow + 1 );
	}
	int	index = indexOf( currow, curcol );
	//image_tmp = new QImage( 128, 128, 8 );
	assert( arrname );
	entries[index] = new PageEntry( arrname, name );

	entrycount++;
	//entries[index]->loadArr( pal );
	curcol++;
}
	

char* TDPage::pageName()
{
	return myname;
}

int TDPage::indexOf( int row, int col )
{
	return (row * numCols()) + col;
}

PageEntry::PageEntry( char* arg_arrname, char* arg_myname )
{
	iserror = false;
	havearr = false;
	pixmap = NULL;
	pal = NULL;
	width = height = origx = origy = 0;
	isanim = false;
	assert( arg_arrname );
	if( strlen( arg_arrname ) >= 256 )
	{
		arg_arrname[255] = '\0';
	}
	strcpy( arrname, arg_arrname );
	assert( arg_arrname );
	if( strlen( arg_myname ) >= 32 )
	{
		arg_myname[31] = '\0';
	}
	strcpy( myname, arg_myname );
}

PageEntry::~PageEntry()
{
	//__named_message( "%p\n", pixmap );
	if( havearr )
		delete pixmap;
}

int PageEntry::loadArr( pal_t* /*pal*/ )
{
	if( havearr )
		return 0;

	texident_t	*ident;
	QImage	*image;

	int	nwidth, nheight;
	int	owidth, oheight;

	ident = texres_i->getTexIdentByIdent( arrname );
	if ( !ident )
	{
		iserror = true;
		return -1;
	}

	pixmap = new QPixmap();

	image = TexIdent_BuildQImage( ident );
	origx = owidth = image->width();
	origy = oheight = image->height();

		
	if( owidth > PMWIDTH || oheight > PMHEIGHT )
	{
		// should work fine with 2^x
		if( owidth >= oheight )
		{
			nwidth = PMWIDTH;
			nheight = qMax( 1, oheight * nwidth / owidth );
		}
		else
		{
			nheight = PMHEIGHT;
			nwidth = qMax( 1, owidth * nheight / oheight );
		}
	} else 
	{
		nwidth = qMax( 1, owidth );
		nheight = qMax( 1, oheight );
	}	
	
	QImage nimage;
	if( (nwidth != owidth) || ( nheight != oheight ))
	{
		nimage = image->scaled( nwidth, nheight, Qt::IgnoreAspectRatio, Qt::SmoothTransformation );
	} else
	{
		nimage = image->copy();
	}

	*pixmap = QPixmap::fromImage( nimage );

	width = nwidth;
	height = nheight;

	delete image;

	havearr = true;
	isanim = false;
	iserror = false;

	return 0;
}

void TDPage::highlightEntry( char* arg_name )
{
	int	i;
	
	assert( arg_name );
	for( i = 0; i < entrycount; i++ )
	{
		if( !strcmp( arg_name, entries[i]->myname ))
		{
			printf( "%s found in row %i col %i\n", arg_name, i/4, i%4 );
			actrow = i/4;
			actcol = i%4;

			ensureCellVisible( actrow, actcol );
//			setTopCell( actrow );
//			updateCell( actrow, actcol, TRUE );
		       
			break;
		} 
	}
      
}
